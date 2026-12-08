"""Yönetici servisi — yalnızca varsayılan kategoriler ve anonim özetler.

Gizlilik kararı gereği yönetici kullanıcıların kişisel hesaplarını, işlemlerini,
bakiyelerini veya kimlik ayrıntılarını kesinlikle görüntüleyemez.
"""

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modeller import (
    VarsayilanKategoriCikti,
    VarsayilanKategoriGirdi,
    YonetimOzetiCikti,
)
from app.orm_modeller import HesapDB, IslemDB, KategoriDB, KullaniciDB


def _simdi_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class YonetimServisi:
    """Sistem genelindeki varsayılan kategorileri ve anonim istatistikleri yönetir."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def varsayilan_kategorileri_listele(self) -> list[VarsayilanKategoriCikti]:
        stmt = (
            select(KategoriDB)
            .where(KategoriDB.kullanici_id.is_(None))
            .order_by(KategoriDB.tur, KategoriDB.ad)
        )
        satirlar = self.db.execute(stmt).scalars().all()
        return [
            VarsayilanKategoriCikti.model_validate(s, from_attributes=True)
            for s in satirlar
        ]

    def varsayilan_kategori_ekle(
        self, veri: VarsayilanKategoriGirdi
    ) -> VarsayilanKategoriCikti:
        kategori = KategoriDB(
            kullanici_id=None,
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
                detail="Bu ad ve türde varsayılan kategori zaten var",
            ) from None
        self.db.refresh(kategori)
        return VarsayilanKategoriCikti.model_validate(kategori, from_attributes=True)

    def _varsayilan_kategori_getir(self, kategori_id: int) -> KategoriDB:
        # Yöneticinin yalnızca kullanici_id=None olan sistem kategorilerine
        # dokunabilmesi için kullanıcı kategorileri 404 ile gizlenir.
        stmt = select(KategoriDB).where(
            KategoriDB.id == kategori_id,
            KategoriDB.kullanici_id.is_(None),
        )
        kategori = self.db.execute(stmt).scalar_one_or_none()
        if kategori is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Varsayılan kategori bulunamadı",
            )
        return kategori

    def varsayilan_kategori_guncelle(
        self, kategori_id: int, veri: VarsayilanKategoriGirdi
    ) -> VarsayilanKategoriCikti:
        kategori = self._varsayilan_kategori_getir(kategori_id)
        kategori.ad = veri.ad
        kategori.tur = veri.tur
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bu ad ve türde varsayılan kategori zaten var",
            ) from None
        self.db.refresh(kategori)
        return VarsayilanKategoriCikti.model_validate(kategori, from_attributes=True)

    def varsayilan_kategori_sil(self, kategori_id: int) -> None:
        kategori = self._varsayilan_kategori_getir(kategori_id)
        self.db.delete(kategori)
        self.db.commit()

    def anonim_ozet_getir(self) -> YonetimOzetiCikti:
        """Yalnızca toplulaştırılmış sayısal özetleri döner; kişisel veri içermez."""
        toplam_kullanici = (
            self.db.scalar(select(func.count()).select_from(KullaniciDB)) or 0
        )
        standart_kullanici = (
            self.db.scalar(
                select(func.count())
                .select_from(KullaniciDB)
                .where(KullaniciDB.rol == "kullanici")
            )
            or 0
        )
        yonetici_sayisi = (
            self.db.scalar(
                select(func.count())
                .select_from(KullaniciDB)
                .where(KullaniciDB.rol == "yonetici")
            )
            or 0
        )
        varsayilan_kategori = (
            self.db.scalar(
                select(func.count())
                .select_from(KategoriDB)
                .where(KategoriDB.kullanici_id.is_(None))
            )
            or 0
        )
        toplam_hesap = self.db.scalar(select(func.count()).select_from(HesapDB)) or 0
        toplam_islem = self.db.scalar(select(func.count()).select_from(IslemDB)) or 0

        return YonetimOzetiCikti(
            toplam_kullanici_sayisi=toplam_kullanici,
            standart_kullanici_sayisi=standart_kullanici,
            yonetici_sayisi=yonetici_sayisi,
            varsayilan_kategori_sayisi=varsayilan_kategori,
            toplam_hesap_sayisi=toplam_hesap,
            toplam_islem_sayisi=toplam_islem,
        )
