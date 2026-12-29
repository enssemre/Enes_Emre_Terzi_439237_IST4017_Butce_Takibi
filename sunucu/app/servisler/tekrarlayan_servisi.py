"""E5 aylık tekrarlayan işlemler: şablon CRUD, vade bildirimi, onaylama ve dönem atlama."""

import calendar
from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import or_, select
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
    IslemDB,
    TekrarlayanDonemKaydiDB,
    TekrarlayanIslemDB,
)
from app.servisler.hesap_servisi import HesapServisi
from app.servisler.islem_servisi import IslemServisi
from app.servisler.kategori_servisi import KategoriServisi
from app.servisler.rapor_servisi import hesap_etiketi_coz

TekrarlayanDurumFiltresi = Literal["aktif", "pasif", "tumu"]
AZAMI_OTOMATIK_DONEM_TEK_TUR = 24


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

    def _engel_durumu_coz(
        self, sablon: TekrarlayanIslemDB
    ) -> tuple[bool, bool, str | None]:
        """Şablonun sıradaki dönemi için `(onaylanabilir, atlanabilir, engel_nedeni)` döner."""
        if sablon.hesap is None or sablon.hesap_id is None:
            return (
                False,
                True,
                "Ödeme hesabı kaldırılmış; yeni bir ödeme kaynağı seçin veya bu dönemi atlayın",
            )
        return True, True, None

    def _ciktisina_cevir(
        self, sablon: TekrarlayanIslemDB, *, bugun_tarih: str
    ) -> TekrarlayanCikti:
        vadesi_geldi = sablon.aktif_mi and sablon.sonraki_tarih <= bugun_tarih
        onaylanabilir, _, engel_nedeni = self._engel_durumu_coz(sablon)
        if not sablon.aktif_mi or not vadesi_geldi:
            onaylanabilir = False

        return TekrarlayanCikti(
            id=sablon.id,
            hesap_id=sablon.hesap_id,
            hesap_adi=hesap_etiketi_coz(
                sablon.hesap_id, sablon.hesap, sablon.hesap_adi_anlik
            ),
            hesap_turu=sablon.hesap.tur if sablon.hesap else None,  # type: ignore[arg-type]
            kategori_id=sablon.kategori_id,
            kategori_adi=sablon.kategori.ad,
            kategori_turu=sablon.kategori.tur,  # type: ignore[arg-type]
            tutar_kurus=sablon.tutar_kurus,
            aciklama=sablon.aciklama,
            siklik=sablon.siklik,  # type: ignore[arg-type]
            baslangic_tarihi=sablon.baslangic_tarihi,
            sonraki_tarih=sablon.sonraki_tarih,
            sonraki_donem=sablon.sonraki_tarih[:7],
            aktif_mi=sablon.aktif_mi,
            otomatik_olustur=sablon.otomatik_olustur,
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
        """Vadesi gelmiş işlemleri en eski dönemden başlayarak bildirir."""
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
                    or_(
                        TekrarlayanIslemDB.otomatik_olustur.is_(False),
                        TekrarlayanIslemDB.hesap_id.is_(None),
                    ),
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
                    kategori_id=s.kategori_id,
                    kategori_adi=s.kategori.ad,
                    kategori_turu=s.kategori.tur,  # type: ignore[arg-type]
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
            otomatik_olustur=veri.otomatik_olustur,
            olusturma_zamani=_simdi_iso(),
        )
        self.db.add(sablon)
        self.db.commit()
        bugun_tarih = _bugun_iso(referans_tarih)
        if veri.otomatik_olustur and veri.baslangic_tarihi <= bugun_tarih:
            tek_sablon_otomatik_isle(
                self.db, sablon.id, referans_tarih=bugun_tarih
            )
        return self._ciktisina_cevir(
            self._sablon_getir(sablon.id), bugun_tarih=bugun_tarih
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

        hesap = HesapServisi(self.db, self.kullanici_id).aktif_hesap_dogrula(
            veri.hesap_id
        )
        kategori = KategoriServisi(
            self.db, self.kullanici_id
        ).aktif_kategori_dogrula(veri.kategori_id)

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
        if veri.otomatik_olustur is not None:
            sablon.otomatik_olustur = veri.otomatik_olustur
        self.db.commit()
        bugun_tarih = _bugun_iso(referans_tarih)
        if (
            sablon.aktif_mi
            and sablon.otomatik_olustur
            and sablon.sonraki_tarih <= bugun_tarih
        ):
            tek_sablon_otomatik_isle(
                self.db, sablon.id, referans_tarih=bugun_tarih
            )
        return self._ciktisina_cevir(
            self._sablon_getir(sablon.id), bugun_tarih=bugun_tarih
        )

    def durum_guncelle(
        self,
        sablon_id: int,
        veri: TekrarlayanDurumGirdi,
        *,
        referans_tarih: str | None = None,
    ) -> TekrarlayanCikti:
        sablon = self._sablon_getir(sablon_id)
        sablon.aktif_mi = veri.aktif_mi
        self.db.commit()
        bugun_tarih = _bugun_iso(referans_tarih)
        if (
            sablon.aktif_mi
            and sablon.otomatik_olustur
            and sablon.sonraki_tarih <= bugun_tarih
        ):
            tek_sablon_otomatik_isle(
                self.db, sablon.id, referans_tarih=bugun_tarih
            )
        return self._ciktisina_cevir(
            self._sablon_getir(sablon.id), bugun_tarih=bugun_tarih
        )

    def sil(self, sablon_id: int) -> None:
        sablon = self._sablon_getir(sablon_id)
        self.db.delete(sablon)
        self.db.commit()

    def _donem_sirasi_ve_tekillik_dogrula(
        self, sablon: TekrarlayanIslemDB, istenen_donem: str
    ) -> None:
        """Aynı isteğin tekrarını ve sıra dışı dönem işlemini `409` ile engeller."""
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

        islem_servisi = IslemServisi(self.db, self.kullanici_id)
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
        """Finansal işlem oluşturmadan en eski bekleyen dönemi atlar."""
        bugun_tarih = _bugun_iso(referans_tarih)
        sablon = self._sablon_getir(sablon_id)

        if not sablon.aktif_mi:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Duraklatılmış tekrarlayan şablonun dönemi atlanamaz",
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


def _donem_zaten_islenmis_mi(db: Session, sablon_id: int, donem: str) -> bool:
    """Aynı şablon ve dönem için işlem veya dönem kaydı olup olmadığını denetler."""
    mevcut_kayit = db.scalar(
        select(TekrarlayanDonemKaydiDB.id)
        .where(
            TekrarlayanDonemKaydiDB.tekrarlayan_islem_id == sablon_id,
            TekrarlayanDonemKaydiDB.donem == donem,
        )
        .limit(1)
    )
    if mevcut_kayit is not None:
        return True
    mevcut_islem = db.scalar(
        select(IslemDB.id)
        .where(
            IslemDB.tekrarlayan_islem_id == sablon_id,
            IslemDB.tekrar_donemi == donem,
        )
        .limit(1)
    )
    return mevcut_islem is not None


def tek_sablon_otomatik_isle(
    db: Session,
    sablon_id: int,
    *,
    referans_tarih: str | None = None,
    azami_donem: int = AZAMI_OTOMATIK_DONEM_TEK_TUR,
) -> int:
    """Aktif ve otomatik moddaki tek bir şablonun vadesi gelmiş dönemlerini işler.

    - Tek turda en fazla `azami_donem` (varsayılan 24) dönem işlenir; kalan
      gecikmiş dönemler sonraki kontrol turlarında tamamlanır.
    - `IntegrityError` (eşzamanlı çalışan başka bir iş parçacığı) oluşursa
      işlem geri alınır ve aynı dönem ikinci kez oluşturulmaz.
    - Her dönem atomik olarak `IslemDB` + `TekrarlayanDonemKaydiDB(durum='otomatik')`
      + `sonraki_tarih` ilerletmesi ile kaydedilir.
    """
    bugun_tarih = _bugun_iso(referans_tarih)
    olusturulan = 0
    deneme = 0

    while deneme < azami_donem:
        sablon = db.execute(
            select(TekrarlayanIslemDB)
            .options(
                joinedload(TekrarlayanIslemDB.hesap),
                joinedload(TekrarlayanIslemDB.kategori),
            )
            .where(TekrarlayanIslemDB.id == sablon_id)
        ).scalar_one_or_none()

        if (
            sablon is None
            or not sablon.aktif_mi
            or not sablon.otomatik_olustur
            or sablon.hesap_id is None
            or sablon.hesap is None
            or sablon.kategori is None
            or sablon.sonraki_tarih > bugun_tarih
        ):
            break

        donem = sablon.sonraki_tarih[:7]
        deneme += 1

        if _donem_zaten_islenmis_mi(db, sablon.id, donem):
            sablon.sonraki_tarih = ay_ekle(
                sablon.sonraki_tarih, sablon.baslangic_tarihi, 1
            )
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
                break
            continue

        simdi = _simdi_iso()
        islem = IslemDB(
            kullanici_id=sablon.kullanici_id,
            hesap_id=sablon.hesap.id,
            hesap_adi_anlik=sablon.hesap.ad,
            kategori_id=sablon.kategori.id,
            kategori_adi_anlik=sablon.kategori.ad,
            tur=sablon.kategori.tur,
            kaynak="tekrarlayan",
            tutar_kurus=sablon.tutar_kurus,
            tarih=sablon.sonraki_tarih,
            aciklama=sablon.aciklama,
            tekrarlayan_islem_id=sablon.id,
            tekrar_donemi=donem,
            olusturma_zamani=simdi,
        )
        db.add(islem)
        try:
            db.flush()
            donem_kaydi = TekrarlayanDonemKaydiDB(
                kullanici_id=sablon.kullanici_id,
                tekrarlayan_islem_id=sablon.id,
                donem=donem,
                durum="otomatik",
                islem_id=islem.id,
                olusturma_zamani=simdi,
            )
            db.add(donem_kaydi)
            sablon.sonraki_tarih = ay_ekle(
                sablon.sonraki_tarih, sablon.baslangic_tarihi, 1
            )
            db.commit()
            olusturulan += 1
        except IntegrityError:
            db.rollback()
            break

    return olusturulan
