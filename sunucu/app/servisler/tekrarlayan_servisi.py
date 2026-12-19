"""E5 aylık tekrarlayan işlemler: şablon CRUD, vade bildirimi, onaylama ve dönem atlama."""

import calendar
from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.modeller import (
    TekrarlayanAtlaCikti,
    TekrarlayanCikti,
    TekrarlayanDonemIslemGirdi,
    TekrarlayanDurumGirdi,
    TekrarlayanGuncelleGirdi,
    TekrarlayanOlusturGirdi,
    TekrarlayanOnayCikti,
    VadesiGelenTekrarlayanCikti,
)
from app.orm_modeller import (
    HesapDB,
    IslemDB,
    KategoriDB,
    KrediEkstresiDB,
    TekrarlayanDonemKaydiDB,
    TekrarlayanIslemDB,
)
from app.servisler.arsiv_servisi import suresi_dolan_arsivleri_temizle
from app.servisler.hesap_servisi import HesapServisi
from app.servisler.islem_servisi import IslemServisi
from app.servisler.kategori_servisi import KategoriServisi
from app.servisler.rapor_servisi import hesap_etiketi_coz

TekrarlayanDurumFiltresi = Literal["aktif", "pasif", "tumu"]


def _simdi_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _bugun_iso(referans_tarih: str | None = None) -> str:
    if referans_tarih is not None:
        return referans_tarih
    return datetime.now(timezone.utc).date().isoformat()


def ay_ekle(mevcut_tarih: str, baslangic_tarihi: str, ay_farki: int = 1) -> str:
    """Başlangıç tarihinin gününü koruyarak aylık sonraki vade tarihini üretir."""
    yil = int(mevcut_tarih[:4])
    ay = int(mevcut_tarih[5:7])
    hedef_gun = int(baslangic_tarihi[8:10])

    toplam_ay = (yil * 12 + (ay - 1)) + ay_farki
    yeni_yil = toplam_ay // 12
    yeni_ay = (toplam_ay % 12) + 1
    ayin_son_gunu = calendar.monthrange(yeni_yil, yeni_ay)[1]
    yeni_gun = min(hedef_gun, ayin_son_gunu)
    return f"{yeni_yil:04d}-{yeni_ay:02d}-{yeni_gun:02d}"


def gecikmis_donem_sayisi_hesapla(
    sonraki_tarih: str, baslangic_tarihi: str, bugun_tarih: str
) -> int:
    """`sonraki_tarih` ile `bugun_tarih` arasındaki bekleyen dönem adedini döner."""
    if sonraki_tarih > bugun_tarih:
        return 0
    sayac = 0
    imlec = sonraki_tarih
    while imlec <= bugun_tarih and sayac < 240:
        sayac += 1
        imlec = ay_ekle(imlec, baslangic_tarihi, 1)
    return sayac


class TekrarlayanServisi:
    """Kullanıcının tekrarlayan işlem şablonlarını ve dönem onay/atlama akışını yönetir."""

    def __init__(self, db: Session, kullanici_id: int) -> None:
        self.db = db
        self.kullanici_id = kullanici_id

    def _sablon_getir(self, sablon_id: int) -> TekrarlayanIslemDB:
        sablon = self.db.execute(
            select(TekrarlayanIslemDB)
            .options(
                joinedload(TekrarlayanIslemDB.hesap),
                joinedload(TekrarlayanIslemDB.kategori),
            )
            .where(TekrarlayanIslemDB.id == sablon_id)
        ).scalar_one_or_none()
        if sablon is None or sablon.kullanici_id != self.kullanici_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Tekrarlayan işlem şablonu bulunamadı",
            )
        return sablon

    def _hesap_kategori_uyumu_dogrula(
        self, hesap: HesapDB, kategori: KategoriDB
    ) -> None:
        # Karar 2: Nakit/banka hesaplarında gelir ve gider serbest; kredi kartında yalnızca gider.
        if hesap.tur == "kredi" and kategori.tur != "gider":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Kredi kartı hesabı için tekrarlayan şablonda yalnızca gider kategorisi seçilebilir",
            )

    def _kredi_ekstresi_kapali_mi(
        self, kredi_hesap_id: int, tarih: str
    ) -> bool:
        ekstreli = self.db.scalar(
            select(KrediEkstresiDB.id)
            .where(
                KrediEkstresiDB.kullanici_id == self.kullanici_id,
                KrediEkstresiDB.kredi_hesap_id == kredi_hesap_id,
                KrediEkstresiDB.donem >= tarih[:7],
            )
            .limit(1)
        )
        return ekstreli is not None

    def _engel_durumu_coz(
        self, sablon: TekrarlayanIslemDB
    ) -> tuple[bool, bool, str | None]:
        """Şablonun sıradaki dönemi için `(onaylanabilir, atlanabilir, engel_nedeni)` döner."""
        if sablon.kategori.arsivlendi_mi:
            return (
                False,
                False,
                "Kategori arşivlenmiş; onaylamak veya düzenlemek için kategoriyi geri yükleyin",
            )
        if sablon.hesap is None or sablon.hesap_id is None:
            return (
                False,
                True,
                "Ödeme hesabı kaldırılmış; yeni bir ödeme kaynağı seçin veya bu dönemi atlayın",
            )
        if sablon.hesap.arsivlendi_mi:
            return (
                False,
                True,
                "Ödeme hesabı arşivlenmiş; onaylamak için hesabı geri yükleyin veya ödeme kaynağını değiştirin",
            )
        if sablon.hesap.tur == "kredi" and sablon.kategori.tur != "gider":
            return (
                False,
                True,
                "Kredi kartı hesabında yalnızca gider kategorisi onaylanabilir",
            )
        if sablon.hesap.tur == "kredi" and self._kredi_ekstresi_kapali_mi(
            sablon.hesap.id, sablon.sonraki_tarih
        ):
            return (
                False,
                True,
                f"Kredi kartında {sablon.sonraki_tarih[:7]} veya sonraki dönem ekstresi bulunduğu için harcama üretilemez; isterseniz dönemi atlayabilirsiniz",
            )
        return True, True, None

    def _ciktisina_cevir(
        self, sablon: TekrarlayanIslemDB, *, bugun_tarih: str
    ) -> TekrarlayanCikti:
        vadesi_geldi = sablon.aktif_mi and sablon.sonraki_tarih <= bugun_tarih
        onaylanabilir, _, engel_nedeni = self._engel_durumu_coz(sablon)
        if not sablon.aktif_mi:
            onaylanabilir = False
        elif not vadesi_geldi:
            onaylanabilir = False

        return TekrarlayanCikti(
            id=sablon.id,
            hesap_id=sablon.hesap_id,
            hesap_adi=hesap_etiketi_coz(
                sablon.hesap_id, sablon.hesap, sablon.hesap_adi_anlik
            ),
            hesap_turu=sablon.hesap.tur if sablon.hesap else None,  # type: ignore[arg-type]
            hesap_arsivli_mi=bool(sablon.hesap.arsivlendi_mi) if sablon.hesap else False,
            kategori_id=sablon.kategori_id,
            kategori_adi=sablon.kategori.ad,
            kategori_turu=sablon.kategori.tur,  # type: ignore[arg-type]
            kategori_arsivli_mi=sablon.kategori.arsivlendi_mi,
            tutar_kurus=sablon.tutar_kurus,
            aciklama=sablon.aciklama,
            siklik=sablon.siklik,  # type: ignore[arg-type]
            baslangic_tarihi=sablon.baslangic_tarihi,
            sonraki_tarih=sablon.sonraki_tarih,
            sonraki_donem=sablon.sonraki_tarih[:7],
            aktif_mi=sablon.aktif_mi,
            vadesi_geldi_mi=vadesi_geldi,
            onaylanabilir_mi=onaylanabilir,
            engel_nedeni=engel_nedeni,
            olusturma_zamani=sablon.olusturma_zamani,
        )

    def listele(
        self,
        durum: TekrarlayanDurumFiltresi = "tumu",
        *,
        referans_tarih: str | None = None,
    ) -> list[TekrarlayanCikti]:
        suresi_dolan_arsivleri_temizle(self.db, self.kullanici_id)
        bugun_tarih = _bugun_iso(referans_tarih)

        stmt = (
            select(TekrarlayanIslemDB)
            .options(
                joinedload(TekrarlayanIslemDB.hesap),
                joinedload(TekrarlayanIslemDB.kategori),
            )
            .where(TekrarlayanIslemDB.kullanici_id == self.kullanici_id)
        )
        if durum == "aktif":
            stmt = stmt.where(TekrarlayanIslemDB.aktif_mi.is_(True))
        elif durum == "pasif":
            stmt = stmt.where(TekrarlayanIslemDB.aktif_mi.is_(False))

        satirlar = (
            self.db.execute(
                stmt.order_by(
                    TekrarlayanIslemDB.aktif_mi.desc(),
                    TekrarlayanIslemDB.sonraki_tarih.asc(),
                    TekrarlayanIslemDB.id.desc(),
                )
            )
            .scalars()
            .all()
        )
        return [
            self._ciktisina_cevir(s, bugun_tarih=bugun_tarih) for s in satirlar
        ]

    def vadesi_gelenleri_listele(
        self, *, referans_tarih: str | None = None
    ) -> list[VadesiGelenTekrarlayanCikti]:
        """Karar 4: Vadesi gelmiş işlemleri en eski dönemden başlayarak bildirir."""
        suresi_dolan_arsivleri_temizle(self.db, self.kullanici_id)
        bugun_tarih = _bugun_iso(referans_tarih)

        satirlar = (
            self.db.execute(
                select(TekrarlayanIslemDB)
                .options(
                    joinedload(TekrarlayanIslemDB.hesap),
                    joinedload(TekrarlayanIslemDB.kategori),
                )
                .where(
                    TekrarlayanIslemDB.kullanici_id == self.kullanici_id,
                    TekrarlayanIslemDB.aktif_mi.is_(True),
                    TekrarlayanIslemDB.sonraki_tarih <= bugun_tarih,
                )
                .order_by(
                    TekrarlayanIslemDB.sonraki_tarih.asc(),
                    TekrarlayanIslemDB.id.asc(),
                )
            )
            .scalars()
            .all()
        )

        sonuc: list[VadesiGelenTekrarlayanCikti] = []
        for s in satirlar:
            onaylanabilir, atlanabilir, engel_nedeni = self._engel_durumu_coz(s)
            gecikmis_sayisi = gecikmis_donem_sayisi_hesapla(
                s.sonraki_tarih, s.baslangic_tarihi, bugun_tarih
            )
            sonuc.append(
                VadesiGelenTekrarlayanCikti(
                    sablon_id=s.id,
                    donem=s.sonraki_tarih[:7],
                    vade_tarihi=s.sonraki_tarih,
                    hesap_id=s.hesap_id,
                    hesap_adi=hesap_etiketi_coz(
                        s.hesap_id, s.hesap, s.hesap_adi_anlik
                    ),
                    hesap_turu=s.hesap.tur if s.hesap else None,  # type: ignore[arg-type]
                    hesap_arsivli_mi=bool(s.hesap.arsivlendi_mi) if s.hesap else False,
                    kategori_id=s.kategori_id,
                    kategori_adi=s.kategori.ad,
                    kategori_turu=s.kategori.tur,  # type: ignore[arg-type]
                    kategori_arsivli_mi=s.kategori.arsivlendi_mi,
                    tutar_kurus=s.tutar_kurus,
                    aciklama=s.aciklama,
                    gecikmis_donem_sayisi=gecikmis_sayisi,
                    onaylanabilir_mi=onaylanabilir,
                    atlanabilir_mi=atlanabilir,
                    engel_nedeni=engel_nedeni,
                )
            )
        return sonuc

    def olustur(
        self, veri: TekrarlayanOlusturGirdi, *, referans_tarih: str | None = None
    ) -> TekrarlayanCikti:
        hesap = HesapServisi(self.db, self.kullanici_id).aktif_hesap_dogrula(
            veri.hesap_id
        )
        kategori = KategoriServisi(
            self.db, self.kullanici_id
        ).aktif_kategori_dogrula(veri.kategori_id)
        self._hesap_kategori_uyumu_dogrula(hesap, kategori)

        sablon = TekrarlayanIslemDB(
            kullanici_id=self.kullanici_id,
            hesap_id=hesap.id,
            hesap_adi_anlik=hesap.ad,
            kategori_id=kategori.id,
            tutar_kurus=veri.tutar_kurus,
            aciklama=veri.aciklama,
            siklik=veri.siklik,
            baslangic_tarihi=veri.baslangic_tarihi,
            sonraki_tarih=veri.baslangic_tarihi,
            aktif_mi=True,
            olusturma_zamani=_simdi_iso(),
        )
        self.db.add(sablon)
        self.db.commit()
        return self._ciktisina_cevir(
            self._sablon_getir(sablon.id), bugun_tarih=_bugun_iso(referans_tarih)
        )

    def guncelle(
        self,
        sablon_id: int,
        veri: TekrarlayanGuncelleGirdi,
        *,
        referans_tarih: str | None = None,
    ) -> TekrarlayanCikti:
        """Ödeme kaynağını veya şablon alanlarını düzenler; geçmiş işlemleri değiştirmez."""
        sablon = self._sablon_getir(sablon_id)
        if sablon.kategori.arsivlendi_mi:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Arşivlenmiş kategoriye bağlı tekrarlayan şablon düzenlenemez",
            )

        hesap = HesapServisi(self.db, self.kullanici_id).aktif_hesap_dogrula(
            veri.hesap_id
        )
        kategori = KategoriServisi(
            self.db, self.kullanici_id
        ).aktif_kategori_dogrula(veri.kategori_id)
        self._hesap_kategori_uyumu_dogrula(hesap, kategori)

        if (
            veri.baslangic_tarihi is not None
            and veri.baslangic_tarihi != sablon.baslangic_tarihi
        ):
            islenmis_donem = self.db.scalar(
                select(TekrarlayanDonemKaydiDB.id)
                .where(TekrarlayanDonemKaydiDB.tekrarlayan_islem_id == sablon.id)
                .limit(1)
            )
            eski_islem = self.db.scalar(
                select(IslemDB.id)
                .where(IslemDB.tekrarlayan_islem_id == sablon.id)
                .limit(1)
            )
            if islenmis_donem is not None or eski_islem is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Daha önce dönem onayı veya atlaması yapılmış şablonun başlangıç tarihi değiştirilemez",
                )
            sablon.baslangic_tarihi = veri.baslangic_tarihi
            sablon.sonraki_tarih = veri.baslangic_tarihi

        sablon.hesap_id = hesap.id
        sablon.hesap_adi_anlik = hesap.ad
        sablon.kategori_id = kategori.id
        sablon.tutar_kurus = veri.tutar_kurus
        sablon.aciklama = veri.aciklama
        self.db.commit()
        return self._ciktisina_cevir(
            self._sablon_getir(sablon.id), bugun_tarih=_bugun_iso(referans_tarih)
        )

    def durum_guncelle(
        self,
        sablon_id: int,
        veri: TekrarlayanDurumGirdi,
        *,
        referans_tarih: str | None = None,
    ) -> TekrarlayanCikti:
        sablon = self._sablon_getir(sablon_id)
        if sablon.kategori.arsivlendi_mi:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Arşivlenmiş kategoriye bağlı tekrarlayan şablon durumu değiştirilemez",
            )
        sablon.aktif_mi = veri.aktif_mi
        self.db.commit()
        return self._ciktisina_cevir(
            self._sablon_getir(sablon.id), bugun_tarih=_bugun_iso(referans_tarih)
        )

    def sil(self, sablon_id: int) -> None:
        sablon = self._sablon_getir(sablon_id)
        self.db.delete(sablon)
        self.db.commit()

    def _donem_sirasi_ve_tekillik_dogrula(
        self, sablon: TekrarlayanIslemDB, istenen_donem: str
    ) -> None:
        """Karar 4 & 5: Aynı isteğin tekrarını ve sıra dışı dönem işlemini `409` ile engeller."""
        beklenen_donem = sablon.sonraki_tarih[:7]
        if istenen_donem != beklenen_donem:
            onceki_kayit = self.db.scalar(
                select(TekrarlayanDonemKaydiDB.id)
                .where(
                    TekrarlayanDonemKaydiDB.tekrarlayan_islem_id == sablon.id,
                    TekrarlayanDonemKaydiDB.donem == istenen_donem,
                )
                .limit(1)
            )
            onceki_islem = self.db.scalar(
                select(IslemDB.id)
                .where(
                    IslemDB.tekrarlayan_islem_id == sablon.id,
                    IslemDB.tekrar_donemi == istenen_donem,
                )
                .limit(1)
            )
            if onceki_kayit is not None or onceki_islem is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"{istenen_donem} dönemi zaten onaylandı veya atlandı; sonraki dönem etkilenmedi",
                )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Önce en eski bekleyen dönem ({beklenen_donem}) işlenmelidir",
            )

        mevcut_kayit = self.db.scalar(
            select(TekrarlayanDonemKaydiDB.id)
            .where(
                TekrarlayanDonemKaydiDB.tekrarlayan_islem_id == sablon.id,
                TekrarlayanDonemKaydiDB.donem == istenen_donem,
            )
            .limit(1)
        )
        mevcut_islem = self.db.scalar(
            select(IslemDB.id)
            .where(
                IslemDB.tekrarlayan_islem_id == sablon.id,
                IslemDB.tekrar_donemi == istenen_donem,
            )
            .limit(1)
        )
        if mevcut_kayit is not None or mevcut_islem is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"{istenen_donem} dönemi zaten işlenmiş",
            )

    def onayla(
        self,
        sablon_id: int,
        veri: TekrarlayanDonemIslemGirdi,
        *,
        referans_tarih: str | None = None,
    ) -> TekrarlayanOnayCikti:
        """Vadesi gelen en eski dönemi kullanıcı onayıyla gerçek işleme dönüştürür."""
        suresi_dolan_arsivleri_temizle(self.db, self.kullanici_id)
        bugun_tarih = _bugun_iso(referans_tarih)
        sablon = self._sablon_getir(sablon_id)

        if not sablon.aktif_mi:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Duraklatılmış tekrarlayan şablon onaylanamaz",
            )

        self._donem_sirasi_ve_tekillik_dogrula(sablon, veri.donem)

        if sablon.sonraki_tarih > bugun_tarih:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"{veri.donem} döneminin vadesi ({sablon.sonraki_tarih}) henüz gelmedi",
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
        self._hesap_kategori_uyumu_dogrula(hesap, kategori)

        islem_servisi = IslemServisi(self.db, self.kullanici_id)
        islem_servisi._kredi_ekstre_donem_kapali_mi_dogrula(
            hesap,
            sablon.sonraki_tarih,
            "Ekstresi oluşturulmuş bir döneme veya öncesine tekrarlayan kredi kartı harcaması üretilemez",
        )

        eksi_uyari = False
        if hesap.tur in ("nakit", "banka") and kategori.tur == "gider":
            if islem_servisi._hesap_guncel_bakiye(hesap) - sablon.tutar_kurus < 0:
                eksi_uyari = True

        simdi = _simdi_iso()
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
            tekrar_donemi=veri.donem,
            olusturma_zamani=simdi,
        )
        self.db.add(islem)
        try:
            self.db.flush()
            donem_kaydi = TekrarlayanDonemKaydiDB(
                kullanici_id=self.kullanici_id,
                tekrarlayan_islem_id=sablon.id,
                donem=veri.donem,
                durum="onaylandi",
                islem_id=islem.id,
                olusturma_zamani=simdi,
            )
            self.db.add(donem_kaydi)
            sablon.sonraki_tarih = ay_ekle(
                sablon.sonraki_tarih, sablon.baslangic_tarihi, 1
            )
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"{veri.donem} dönemi zaten işlenmiş",
            ) from None

        return TekrarlayanOnayCikti(
            sablon=self._ciktisina_cevir(
                self._sablon_getir(sablon.id), bugun_tarih=bugun_tarih
            ),
            islem=islem_servisi._ciktisina_cevir(
                islem_servisi._islem_getir(islem.id)
            ),
            onaylanan_donem=veri.donem,
            mesaj=f"{veri.donem} dönemi onaylandı ve işlem oluşturuldu",
        )

    def atla(
        self,
        sablon_id: int,
        veri: TekrarlayanDonemIslemGirdi,
        *,
        referans_tarih: str | None = None,
    ) -> TekrarlayanAtlaCikti:
        """Karar 4 & 5: Finansal işlem oluşturmadan en eski bekleyen dönemi atlar."""
        suresi_dolan_arsivleri_temizle(self.db, self.kullanici_id)
        bugun_tarih = _bugun_iso(referans_tarih)
        sablon = self._sablon_getir(sablon_id)

        if not sablon.aktif_mi:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Duraklatılmış tekrarlayan şablonun dönemi atlanamaz",
            )
        if sablon.kategori.arsivlendi_mi:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Arşivlenmiş kategoriye bağlı tekrarlayan şablonun dönemi atlanamaz",
            )

        self._donem_sirasi_ve_tekillik_dogrula(sablon, veri.donem)

        if sablon.sonraki_tarih > bugun_tarih:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"{veri.donem} döneminin vadesi ({sablon.sonraki_tarih}) henüz gelmedi",
            )

        donem_kaydi = TekrarlayanDonemKaydiDB(
            kullanici_id=self.kullanici_id,
            tekrarlayan_islem_id=sablon.id,
            donem=veri.donem,
            durum="atlandi",
            islem_id=None,
            olusturma_zamani=_simdi_iso(),
        )
        self.db.add(donem_kaydi)
        sablon.sonraki_tarih = ay_ekle(
            sablon.sonraki_tarih, sablon.baslangic_tarihi, 1
        )
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"{veri.donem} dönemi zaten işlenmiş",
            ) from None

        return TekrarlayanAtlaCikti(
            sablon=self._ciktisina_cevir(
                self._sablon_getir(sablon.id), bugun_tarih=bugun_tarih
            ),
            atlanan_donem=veri.donem,
            mesaj=f"{veri.donem} dönemi işlem oluşturulmadan atlandı",
        )
