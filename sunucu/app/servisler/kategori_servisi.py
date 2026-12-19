"""Kategori yönetimi (varsayılan + kişisel) ve 30 günlük kişisel kategori arşivi."""

from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modeller import (
    KategoriBagliButceOzeti,
    KategoriBagliKayitOzetiCikti,
    KategoriBagliTekrarlayanOzeti,
    KategoriCikti,
    KategoriGuncelleGirdi,
    KategoriOlusturGirdi,
)
from app.orm_modeller import ButceDB, HesapDB, IslemDB, KategoriDB, TekrarlayanIslemDB
from app.servisler.arsiv_servisi import (
    arsiv_zamanlari_hesapla,
    suresi_dolan_arsivleri_temizle,
)

KategoriDurumFiltresi = Literal["aktif", "arsiv", "tumu"]


def _simdi_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _kategori_ciktisina_cevir(kategori: KategoriDB) -> KategoriCikti:
    return KategoriCikti(
        id=kategori.id,
        ad=kategori.ad,
        tur=kategori.tur,  # type: ignore[arg-type]
        varsayilan_mi=kategori.kullanici_id is None,
        arsivlendi_mi=kategori.arsivlendi_mi,
        arsivlenme_zamani=kategori.arsivlenme_zamani,
        kalici_silme_zamani=kategori.kalici_silme_zamani,
        olusturma_zamani=kategori.olusturma_zamani,
    )


class KategoriServisi:
    """Kullanıcının kendi kategorilerini ve paylaşılan varsayılan kategorileri sunar."""

    def __init__(self, db: Session, kullanici_id: int) -> None:
        self.db = db
        self.kullanici_id = kullanici_id

    def _kategori_getir_ve_sahiplik_denetle(self, kategori_id: int) -> KategoriDB:
        """Kullanıcının erişebildiği (kendine ait veya varsayılan) kategoriyi döner."""
        kategori = self.db.get(KategoriDB, kategori_id)
        if kategori is None or (
            kategori.kullanici_id is not None
            and kategori.kullanici_id != self.kullanici_id
        ):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Kategori bulunamadı",
            )
        return kategori

    def _kisisel_kategori_getir(self, kategori_id: int) -> KategoriDB:
        """Yalnızca kullanıcıya ait özel kategoriyi döner; varsayılana dokunursa 403."""
        kategori = self._kategori_getir_ve_sahiplik_denetle(kategori_id)
        if kategori.kullanici_id is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Varsayılan kategorileri yalnızca yönetici düzenleyebilir",
            )
        return kategori

    def aktif_kategori_dogrula(self, kategori_id: int) -> KategoriDB:
        """Yeni işlem, bütçe veya tekrarlayan kural için aktif kategori doğrular.

        Hem kişisel hem varsayılan kategorilerde arşiv durumu sunucu katmanında
        409 ile engellenir.
        """
        kategori = self._kategori_getir_ve_sahiplik_denetle(kategori_id)
        if kategori.arsivlendi_mi:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Arşivlenmiş kategoriyle yeni işlem, bütçe veya tekrarlayan kayıt oluşturulamaz",
            )
        return kategori

    def listele(
        self,
        durum: KategoriDurumFiltresi = "aktif",
        tur: Literal["gelir", "gider"] | None = None,
        simdi: datetime | None = None,
    ) -> list[KategoriCikti]:
        suresi_dolan_arsivleri_temizle(self.db, self.kullanici_id, simdi=simdi)

        stmt = select(KategoriDB).where(
            or_(
                KategoriDB.kullanici_id.is_(None),
                KategoriDB.kullanici_id == self.kullanici_id,
            )
        )
        if durum == "aktif":
            stmt = stmt.where(KategoriDB.arsivlendi_mi.is_(False))
        elif durum == "arsiv":
            # Arşiv sekmesinde kullanıcının yalnızca kendi arşivlediği kategoriler yönetilir;
            # geçmişte kullanılan varsayılanlar işlem/bütçe ekranlarında görünür kalır.
            stmt = stmt.where(
                KategoriDB.kullanici_id == self.kullanici_id,
                KategoriDB.arsivlendi_mi.is_(True),
            )
        if tur is not None:
            stmt = stmt.where(KategoriDB.tur == tur)

        satirlar = (
            self.db.execute(
                stmt.order_by(
                    KategoriDB.kullanici_id.is_not(None),
                    KategoriDB.tur,
                    KategoriDB.ad,
                )
            )
            .scalars()
            .all()
        )
        return [_kategori_ciktisina_cevir(s) for s in satirlar]

    def olustur(self, veri: KategoriOlusturGirdi) -> KategoriCikti:
        kategori = KategoriDB(
            kullanici_id=self.kullanici_id,
            ad=veri.ad,
            tur=veri.tur,
            olusturma_zamani=_simdi_iso(),
        )
        self.db.add(kategori)
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bu ad ve türde aktif kategoriniz zaten var",
            ) from None
        self.db.refresh(kategori)
        return _kategori_ciktisina_cevir(kategori)

    def guncelle(
        self, kategori_id: int, veri: KategoriGuncelleGirdi
    ) -> KategoriCikti:
        kategori = self._kisisel_kategori_getir(kategori_id)
        if kategori.arsivlendi_mi:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Arşivlenmiş kategori düzenlenemez, önce geri yükleyin",
            )
        if kategori.tur != veri.tur:
            bagli_butce = self.db.scalar(
                select(ButceDB.id)
                .where(
                    ButceDB.kullanici_id == self.kullanici_id,
                    ButceDB.kategori_id == kategori.id,
                )
                .limit(1)
            )
            if bagli_butce is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Bağlı bütçesi bulunan kategorinin türü değiştirilemez",
                )
            if veri.tur == "gelir":
                kredi_tekrarlayan = self.db.scalar(
                    select(TekrarlayanIslemDB.id)
                    .join(HesapDB, HesapDB.id == TekrarlayanIslemDB.hesap_id)
                    .where(
                        TekrarlayanIslemDB.kullanici_id == self.kullanici_id,
                        TekrarlayanIslemDB.kategori_id == kategori.id,
                        HesapDB.tur == "kredi",
                    )
                    .limit(1)
                )
                if kredi_tekrarlayan is not None:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Kredi kartına bağlı tekrarlayan işlem şablonu bulunan kategorinin türü gelire çevrilemez",
                    )
        kategori.ad = veri.ad
        kategori.tur = veri.tur

        # Bağlı işlemlerin anlık kategori adı güncel adla senkronize tutulur.
        bagli_islemler = (
            self.db.execute(
                select(IslemDB).where(
                    IslemDB.kullanici_id == self.kullanici_id,
                    IslemDB.kategori_id == kategori.id,
                )
            )
            .scalars()
            .all()
        )
        for islem in bagli_islemler:
            islem.kategori_adi_anlik = veri.ad

        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bu ad ve türde aktif kategoriniz zaten var",
            ) from None
        self.db.refresh(kategori)
        return _kategori_ciktisina_cevir(kategori)

    def arsivle(
        self, kategori_id: int, simdi: datetime | None = None
    ) -> KategoriCikti:
        kategori = self._kisisel_kategori_getir(kategori_id)
        if kategori.arsivlendi_mi:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bu kategori zaten arşivlenmiş",
            )
        arsiv_zamani, silme_zamani = arsiv_zamanlari_hesapla(simdi)
        kategori.arsivlendi_mi = True
        kategori.arsivlenme_zamani = arsiv_zamani
        kategori.kalici_silme_zamani = silme_zamani
        self.db.commit()
        self.db.refresh(kategori)
        return _kategori_ciktisina_cevir(kategori)

    def geri_yukle(
        self, kategori_id: int, simdi: datetime | None = None
    ) -> KategoriCikti:
        suresi_dolan_arsivleri_temizle(self.db, self.kullanici_id, simdi=simdi)
        kategori = self._kisisel_kategori_getir(kategori_id)
        if not kategori.arsivlendi_mi:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bu kategori zaten aktif durumda",
            )
        kategori.arsivlendi_mi = False
        kategori.arsivlenme_zamani = None
        kategori.kalici_silme_zamani = None
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Aynı ad ve türde başka bir aktif kategoriniz bulunduğu için geri yüklenemedi",
            ) from None
        self.db.refresh(kategori)
        return _kategori_ciktisina_cevir(kategori)

    def bagli_kayitlari_getir(
        self, kategori_id: int, simdi: datetime | None = None
    ) -> KategoriBagliKayitOzetiCikti:
        """Arşivli veya aktif kategoriye bağlı geçmiş işlem/bütçe/tekrarlayan özetini döner."""
        suresi_dolan_arsivleri_temizle(self.db, self.kullanici_id, simdi=simdi)
        kategori = self._kategori_getir_ve_sahiplik_denetle(kategori_id)

        islem_sayisi = (
            self.db.scalar(
                select(func.count())
                .select_from(IslemDB)
                .where(
                    IslemDB.kullanici_id == self.kullanici_id,
                    IslemDB.kategori_id == kategori.id,
                )
            )
            or 0
        )
        butceler = (
            self.db.execute(
                select(ButceDB)
                .where(
                    ButceDB.kullanici_id == self.kullanici_id,
                    ButceDB.kategori_id == kategori.id,
                )
                .order_by(ButceDB.ay.desc())
            )
            .scalars()
            .all()
        )
        tekrarlayanlar = (
            self.db.execute(
                select(TekrarlayanIslemDB)
                .where(
                    TekrarlayanIslemDB.kullanici_id == self.kullanici_id,
                    TekrarlayanIslemDB.kategori_id == kategori.id,
                )
                .order_by(TekrarlayanIslemDB.id.desc())
            )
            .scalars()
            .all()
        )

        return KategoriBagliKayitOzetiCikti(
            kategori=_kategori_ciktisina_cevir(kategori),
            islem_sayisi=islem_sayisi,
            butceler=[
                KategoriBagliButceOzeti.model_validate(b, from_attributes=True)
                for b in butceler
            ],
            tekrarlayanlar=[
                KategoriBagliTekrarlayanOzeti.model_validate(
                    t, from_attributes=True
                )
                for t in tekrarlayanlar
            ],
        )
