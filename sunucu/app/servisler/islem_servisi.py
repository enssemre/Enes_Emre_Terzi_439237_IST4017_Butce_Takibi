"""Gelir ve gider işlemleri CRUD, süzgeçleme, sayfalama ve kategori anlık görüntüsü."""

from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.modeller import (
    IslemCikti,
    IslemGuncelleGirdi,
    IslemOlusturGirdi,
    IslemTuru,
    tarih_bicimini_dogrula,
)
from app.orm_modeller import HesapDB, IslemDB, KrediEkstresiDB, TekrarlayanIslemDB
from app.servisler.arsiv_servisi import suresi_dolan_arsivleri_temizle
from app.servisler.hesap_servisi import HesapServisi
from app.servisler.kategori_servisi import KategoriServisi
from app.servisler.rapor_servisi import hesap_etiketi_coz, kategori_etiketi_coz


class IslemServisi:
    """Kullanıcıya özel işlem kayıtlarını sahiplik ve arşiv kurallarıyla yönetir."""

    def __init__(self, db: Session, kullanici_id: int) -> None:
        self.db = db
        self.kullanici_id = kullanici_id

    def _islem_getir(self, islem_id: int) -> IslemDB:
        islem = self.db.execute(
            select(IslemDB)
            .options(joinedload(IslemDB.hesap), joinedload(IslemDB.kategori))
            .where(IslemDB.id == islem_id)
        ).scalar_one_or_none()
        if islem is None or islem.kullanici_id != self.kullanici_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="İşlem bulunamadı",
            )
        return islem

    def _ciktisina_cevir(self, islem: IslemDB) -> IslemCikti:
        kategori_adi, silindi_mi, arsivli_mi = kategori_etiketi_coz(
            islem.kategori_id,
            islem.kategori,
            islem.kategori_adi_anlik,
            islem_turu=islem.tur,
        )
        return IslemCikti(
            id=islem.id,
            hesap_id=islem.hesap_id,
            hesap_adi=hesap_etiketi_coz(
                islem.hesap_id, islem.hesap, islem.hesap_adi_anlik
            ),
            karsi_hesap_id=islem.karsi_hesap_id,
            kategori_id=islem.kategori_id,
            kategori_adi=kategori_adi,
            kategori_silindi_mi=silindi_mi,
            kategori_arsivli_mi=arsivli_mi,
            tur=islem.tur,  # type: ignore[arg-type]
            kaynak=islem.kaynak,  # type: ignore[arg-type]
            tutar_kurus=islem.tutar_kurus,
            tarih=islem.tarih,
            aciklama=islem.aciklama,
            eksi_bakiye_uyari=islem.eksi_bakiye_uyari,
            asgari_alti_uyari=islem.asgari_alti_uyari,
            kredi_ekstre_id=islem.kredi_ekstre_id,
            olusturma_zamani=islem.olusturma_zamani,
        )

    def _hesap_guncel_bakiye(self, hesap: HesapDB) -> int:
        bakiyeler = HesapServisi(
            self.db, self.kullanici_id
        )._bakiye_haritasi_hesapla([hesap])
        return bakiyeler[hesap.id][0]

    def listele(
        self,
        *,
        baslangic: str | None = None,
        bitis: str | None = None,
        hesap_id: int | None = None,
        kategori_id: int | None = None,
        tur: IslemTuru | None = None,
        sayfa: int = 1,
        boyut: int = 20,
        simdi: datetime | None = None,
    ) -> tuple[list[IslemCikti], int]:
        suresi_dolan_arsivleri_temizle(self.db, self.kullanici_id, simdi=simdi)

        kosullar = [IslemDB.kullanici_id == self.kullanici_id]

        if baslangic is not None:
            try:
                kosullar.append(IslemDB.tarih >= tarih_bicimini_dogrula(baslangic))
            except ValueError as err:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=str(err),
                ) from None

        if bitis is not None:
            try:
                kosullar.append(IslemDB.tarih <= tarih_bicimini_dogrula(bitis))
            except ValueError as err:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=str(err),
                ) from None

        if hesap_id is not None:
            kosullar.append(
                or_(
                    IslemDB.hesap_id == hesap_id,
                    IslemDB.karsi_hesap_id == hesap_id,
                )
            )
        if kategori_id is not None:
            kosullar.append(IslemDB.kategori_id == kategori_id)
        if tur is not None:
            kosullar.append(IslemDB.tur == tur)

        toplam = (
            self.db.scalar(
                select(func.count()).select_from(IslemDB).where(*kosullar)
            )
            or 0
        )

        satirlar = (
            self.db.execute(
                select(IslemDB)
                .options(joinedload(IslemDB.hesap), joinedload(IslemDB.kategori))
                .where(*kosullar)
                .order_by(IslemDB.tarih.desc(), IslemDB.id.desc())
                .limit(boyut)
                .offset((sayfa - 1) * boyut)
            )
            .scalars()
            .all()
        )
        return [self._ciktisina_cevir(s) for s in satirlar], int(toplam)

    def detay_getir(
        self, islem_id: int, simdi: datetime | None = None
    ) -> IslemCikti:
        suresi_dolan_arsivleri_temizle(self.db, self.kullanici_id, simdi=simdi)
        return self._ciktisina_cevir(self._islem_getir(islem_id))

    def olustur(self, veri: IslemOlusturGirdi) -> IslemCikti:
        hesap = HesapServisi(self.db, self.kullanici_id).aktif_hesap_dogrula(
            veri.hesap_id
        )
        kategori = KategoriServisi(
            self.db, self.kullanici_id
        ).aktif_kategori_dogrula(veri.kategori_id)

        if hesap.tur == "kredi" and kategori.tur != "gider":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Kredi kartı hesabına yalnızca gider işlemi kaydedilebilir",
            )
        self._kredi_ekstre_donem_kapali_mi_dogrula(
            hesap,
            veri.tarih,
            "Ekstresi oluşturulmuş bir döneme veya öncesine yeni kredi kartı harcaması eklenemez",
        )

        # Nakit/banka gideri bakiyeyi aşarsa işlem engellenmez, eksi bakiye uyarısı işaretlenir.
        eksi_uyari = False
        if hesap.tur in ("nakit", "banka") and kategori.tur == "gider":
            mevcut_bakiye = self._hesap_guncel_bakiye(hesap)
            if mevcut_bakiye - veri.tutar_kurus < 0:
                eksi_uyari = True

        islem = IslemDB(
            kullanici_id=self.kullanici_id,
            hesap_id=hesap.id,
            hesap_adi_anlik=hesap.ad,
            kategori_id=kategori.id,
            kategori_adi_anlik=kategori.ad,
            tur=kategori.tur,
            kaynak="elle",
            tutar_kurus=veri.tutar_kurus,
            tarih=veri.tarih,
            aciklama=veri.aciklama,
            eksi_bakiye_uyari=eksi_uyari,
            olusturma_zamani=datetime.now(timezone.utc).isoformat(),
        )
        self.db.add(islem)
        self.db.commit()
        return self._ciktisina_cevir(self._islem_getir(islem.id))

    def _kredi_ekstre_donem_kapali_mi_dogrula(
        self, hesap: HesapDB, tarih: str, detay: str
    ) -> None:
        """Kartta işlem ayını veya daha sonraki bir ayı kapsayan ekstre varsa 409 döner."""
        if hesap.tur != "kredi":
            return
        ekstreli = self.db.scalar(
            select(KrediEkstresiDB.id)
            .where(
                KrediEkstresiDB.kullanici_id == self.kullanici_id,
                KrediEkstresiDB.kredi_hesap_id == hesap.id,
                KrediEkstresiDB.donem >= tarih[:7],
            )
            .limit(1)
        )
        if ekstreli is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=detay,
            )

    def _kredi_harcama_koruma_denetle(
        self,
        islem: IslemDB,
        *,
        silme: bool,
        hedef_hesap: HesapDB | None = None,
        yeni_tutar_kurus: int | None = None,
        yeni_tarih: str | None = None,
    ) -> None:
        """Ekstreye alınmış veya ödemesi yapılmış kredi harcamalarının bozulmasını önler."""
        kaynak_kredi = (
            islem.tur == "gider"
            and islem.hesap is not None
            and islem.hesap.tur == "kredi"
        )
        if kaynak_kredi:
            ekstreli_donem = self.db.scalar(
                select(KrediEkstresiDB.id)
                .where(
                    KrediEkstresiDB.kullanici_id == self.kullanici_id,
                    KrediEkstresiDB.kredi_hesap_id == islem.hesap_id,
                    KrediEkstresiDB.donem >= islem.tarih[:7],
                )
                .limit(1)
            )
            if ekstreli_donem is not None:
                if silme:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Ekstreye alınmış döneme ait kredi kartı harcaması silinemez",
                    )
                if (
                    (hedef_hesap is not None and hedef_hesap.id != islem.hesap_id)
                    or (yeni_tarih is not None and yeni_tarih != islem.tarih)
                    or (
                        yeni_tutar_kurus is not None
                        and yeni_tutar_kurus != islem.tutar_kurus
                    )
                ):
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Ekstreye alınmış döneme ait kredi kartı harcamasının tutarı, tarihi veya hesabı değiştirilemez",
                    )

        if (
            not silme
            and hedef_hesap is not None
            and hedef_hesap.tur == "kredi"
            and yeni_tarih is not None
            and (hedef_hesap.id != islem.hesap_id or yeni_tarih != islem.tarih)
        ):
            self._kredi_ekstre_donem_kapali_mi_dogrula(
                hedef_hesap,
                yeni_tarih,
                "Harcama, ekstresi oluşturulmuş bir kredi kartı dönemine taşınamaz",
            )

        if kaynak_kredi and islem.hesap is not None:
            if silme or (
                hedef_hesap is not None and hedef_hesap.id != islem.hesap_id
            ):
                gider_fark = -islem.tutar_kurus
            elif yeni_tutar_kurus is not None and yeni_tutar_kurus < islem.tutar_kurus:
                gider_fark = yeni_tutar_kurus - islem.tutar_kurus
            else:
                gider_fark = 0

            if gider_fark < 0:
                HesapServisi(
                    self.db, self.kullanici_id
                ).kredi_borclanma_alt_siniri_dogrula(
                    islem.hesap, gider_fark_kurus=gider_fark
                )

    def guncelle(self, islem_id: int, veri: IslemGuncelleGirdi) -> IslemCikti:
        islem = self._islem_getir(islem_id)
        if islem.tur in ("kredi_odemesi", "kredi_faizi"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Kredi ödeme ve faiz kayıtları bu uç noktadan düzenlenemez",
            )

        hesap = HesapServisi(self.db, self.kullanici_id).aktif_hesap_dogrula(
            veri.hesap_id
        )
        kategori = KategoriServisi(
            self.db, self.kullanici_id
        ).aktif_kategori_dogrula(veri.kategori_id)

        if hesap.tur == "kredi" and kategori.tur != "gider":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Kredi kartı hesabına yalnızca gider işlemi kaydedilebilir",
            )

        self._kredi_harcama_koruma_denetle(
            islem,
            silme=False,
            hedef_hesap=hesap,
            yeni_tutar_kurus=veri.tutar_kurus,
            yeni_tarih=veri.tarih,
        )

        islem.hesap_id = hesap.id
        islem.hesap_adi_anlik = hesap.ad
        islem.kategori_id = kategori.id
        islem.kategori_adi_anlik = kategori.ad
        islem.tur = kategori.tur
        islem.tutar_kurus = veri.tutar_kurus
        islem.tarih = veri.tarih
        islem.aciklama = veri.aciklama
        self.db.commit()
        return self._ciktisina_cevir(self._islem_getir(islem.id))

    def sil(self, islem_id: int) -> None:
        islem = self._islem_getir(islem_id)
        if islem.tur in ("kredi_odemesi", "kredi_faizi"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Kredi ödeme ve faiz kayıtları bu uç noktadan silinemez",
            )
        self._kredi_harcama_koruma_denetle(islem, silme=True)
        self.db.delete(islem)
        self.db.commit()

    def tekrarlayan_sablondan_islem_uret(
        self, sablon_id: int, donem: str
    ) -> IslemCikti:
        """Arşivli hesap/kategoriye bağlı tekrarlayan şablondan üretimi sunucuda engeller."""
        sablon = self.db.get(TekrarlayanIslemDB, sablon_id)
        if sablon is None or sablon.kullanici_id != self.kullanici_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Tekrarlayan işlem şablonu bulunamadı",
            )

        if sablon.hesap_id is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Tekrarlayan şablona bağlı ödeme hesabı bulunmuyor",
            )
        hesap = HesapServisi(self.db, self.kullanici_id).aktif_hesap_dogrula(
            sablon.hesap_id
        )
        kategori = KategoriServisi(
            self.db, self.kullanici_id
        ).aktif_kategori_dogrula(sablon.kategori_id)

        if hesap.tur == "kredi" and kategori.tur != "gider":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Kredi kartı hesabına yalnızca gider işlemi kaydedilebilir",
            )
        self._kredi_ekstre_donem_kapali_mi_dogrula(
            hesap,
            sablon.sonraki_tarih,
            "Ekstresi oluşturulmuş bir döneme veya öncesine tekrarlayan kredi kartı harcaması üretilemez",
        )

        eksi_uyari = False
        if hesap.tur in ("nakit", "banka") and kategori.tur == "gider":
            if self._hesap_guncel_bakiye(hesap) - sablon.tutar_kurus < 0:
                eksi_uyari = True

        islem = IslemDB(
            kullanici_id=self.kullanici_id,
            hesap_id=hesap.id,
            hesap_adi_anlik=hesap.ad,
            kategori_id=kategori.id,
            kategori_adi_anlik=kategori.ad,
            tur=kategori.tur,
            kaynak="tekrarlayan",
            tutar_kurus=sablon.tutar_kurus,
            tarih=sablon.sonraki_tarih,
            aciklama=sablon.aciklama,
            eksi_bakiye_uyari=eksi_uyari,
            tekrarlayan_islem_id=sablon.id,
            tekrar_donemi=donem,
            olusturma_zamani=datetime.now(timezone.utc).isoformat(),
        )
        self.db.add(islem)
        self.db.commit()
        return self._ciktisina_cevir(self._islem_getir(islem.id))
