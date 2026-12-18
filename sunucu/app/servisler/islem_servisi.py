"""Gelir ve gider işlemleri CRUD, süzgeçleme, sayfalama ve kategori anlık görüntüsü."""

from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.modeller import (
    IslemCikti,
    IslemGuncelleGirdi,
    IslemOlusturGirdi,
    IslemTuru,
    tarih_bicimini_dogrula,
)
from app.orm_modeller import HesapDB, IslemDB, TekrarlayanIslemDB
from app.servisler.arsiv_servisi import suresi_dolan_arsivleri_temizle
from app.servisler.hesap_servisi import HesapServisi
from app.servisler.kategori_servisi import KategoriServisi
from app.servisler.rapor_servisi import kategori_etiketi_coz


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
        )
        return IslemCikti(
            id=islem.id,
            hesap_id=islem.hesap_id,
            hesap_adi=islem.hesap.ad if islem.hesap is not None else "Bilinmeyen hesap",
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
            kosullar.append(IslemDB.hesap_id == hesap_id)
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

        # Nakit/banka gideri bakiyeyi aşarsa işlem engellenmez, eksi bakiye uyarısı işaretlenir.
        eksi_uyari = False
        if hesap.tur in ("nakit", "banka") and kategori.tur == "gider":
            mevcut_bakiye = self._hesap_guncel_bakiye(hesap)
            if mevcut_bakiye - veri.tutar_kurus < 0:
                eksi_uyari = True

        islem = IslemDB(
            kullanici_id=self.kullanici_id,
            hesap_id=hesap.id,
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

        islem.hesap_id = hesap.id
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

        hesap = HesapServisi(self.db, self.kullanici_id).aktif_hesap_dogrula(
            sablon.hesap_id
        )
        kategori = KategoriServisi(
            self.db, self.kullanici_id
        ).aktif_kategori_dogrula(sablon.kategori_id)

        eksi_uyari = False
        if hesap.tur in ("nakit", "banka") and kategori.tur == "gider":
            if self._hesap_guncel_bakiye(hesap) - sablon.tutar_kurus < 0:
                eksi_uyari = True

        islem = IslemDB(
            kullanici_id=self.kullanici_id,
            hesap_id=hesap.id,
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
