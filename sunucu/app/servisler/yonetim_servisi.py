"""Yönetici servisi — yalnızca varsayılan kategoriler ve anonim özetler.

Gizlilik kararı gereği yönetici kullanıcıların kişisel hesaplarını, işlemlerini,
bakiyelerini veya kimlik ayrıntılarını kesinlikle görüntüleyemez. Varsayılan
kategoriler tüm kullanıcılarla paylaşıldığı için kalıcı olarak silinmez;
yalnızca arşivlenir ve geri yüklenir.
"""

from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modeller import (
    VarsayilanKategoriCikti,
    VarsayilanKategoriGirdi,
    YonetimOzetiCikti,
)
from app.orm_modeller import (
    ButceDB,
    HesapDB,
    IslemDB,
    KategoriDB,
    KullaniciDB,
    TekrarlayanIslemDB,
)

VarsayilanKategoriDurumu = Literal["tumu", "aktif", "arsiv"]


def _simdi_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class YonetimServisi:
    """Sistem genelindeki varsayılan kategorileri ve anonim istatistikleri yönetir."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def varsayilan_kategorileri_listele(
        self, durum: VarsayilanKategoriDurumu = "tumu"
    ) -> list[VarsayilanKategoriCikti]:
        stmt = select(KategoriDB).where(KategoriDB.kullanici_id.is_(None))
        if durum == "aktif":
            stmt = stmt.where(KategoriDB.arsivlendi_mi.is_(False))
        elif durum == "arsiv":
            stmt = stmt.where(KategoriDB.arsivlendi_mi.is_(True))

        satirlar = (
            self.db.execute(
                stmt.order_by(
                    KategoriDB.arsivlendi_mi, KategoriDB.tur, KategoriDB.ad
                )
            )
            .scalars()
            .all()
        )
        return [
            VarsayilanKategoriCikti.model_validate(s, from_attributes=True)
            for s in satirlar
        ]

    def varsayilan_kategori_ekle(
        self, veri: VarsayilanKategoriGirdi
    ) -> VarsayilanKategoriCikti:
        # Arşivlenmiş varsayılan kategoriyle aynı ad/tür geldiğinde otomatik geri
        # yükleme yapılmaz; yöneticiye 409 ile arşivden geri yüklemesi bildirilir.
        mevcut = self.db.execute(
            select(KategoriDB).where(
                KategoriDB.kullanici_id.is_(None),
                KategoriDB.ad == veri.ad,
                KategoriDB.tur == veri.tur,
            )
        ).scalar_one_or_none()
        if mevcut is not None:
            if mevcut.arsivlendi_mi:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Bu ad ve türde arşivlenmiş bir varsayılan kategori var; yeniden eklemek yerine arşivden geri yükleyin",
                )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bu ad ve türde varsayılan kategori zaten var",
            )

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
        if kategori.arsivlendi_mi:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Arşivlenmiş varsayılan kategori düzenlenemez, önce geri yükleyin",
            )
        if kategori.tur != veri.tur:
            bagli_butce = self.db.scalar(
                select(ButceDB.id)
                .where(ButceDB.kategori_id == kategori.id)
                .limit(1)
            )
            if bagli_butce is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Bağlı bütçesi bulunan varsayılan kategorinin türü değiştirilemez",
                )
            if veri.tur == "gelir":
                kredi_tekrarlayan = self.db.scalar(
                    select(TekrarlayanIslemDB.id)
                    .join(HesapDB, HesapDB.id == TekrarlayanIslemDB.hesap_id)
                    .where(
                        TekrarlayanIslemDB.kategori_id == kategori.id,
                        HesapDB.tur == "kredi",
                    )
                    .limit(1)
                )
                if kredi_tekrarlayan is not None:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Kredi kartına bağlı tekrarlayan işlem şablonu bulunan varsayılan kategorinin türü gelire çevrilemez",
                    )
        eski_ad = kategori.ad
        kategori.ad = veri.ad
        kategori.tur = veri.tur
        try:
            self.db.flush()
            if eski_ad != veri.ad:
                # Varsayılan kategori adı değiştiğinde bağlı işlemlerin anlık
                # kategori adını da güncelleyerek silme/rapor tutarlılığını koru.
                self.db.execute(
                    update(IslemDB)
                    .where(IslemDB.kategori_id == kategori.id)
                    .values(kategori_adi_anlik=veri.ad)
                )
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bu ad ve türde varsayılan kategori zaten var",
            ) from None
        self.db.refresh(kategori)
        return VarsayilanKategoriCikti.model_validate(kategori, from_attributes=True)

    def varsayilan_kategori_arsivle(
        self, kategori_id: int
    ) -> VarsayilanKategoriCikti:
        """Varsayılan kategoriyi geçmiş kullanıcı verisini korumak için arşivler."""
        kategori = self._varsayilan_kategori_getir(kategori_id)
        if kategori.arsivlendi_mi:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bu varsayılan kategori zaten arşivlenmiş",
            )
        kategori.arsivlendi_mi = True
        kategori.arsivlenme_zamani = _simdi_iso()
        kategori.kalici_silme_zamani = None
        self.db.commit()
        self.db.refresh(kategori)
        return VarsayilanKategoriCikti.model_validate(kategori, from_attributes=True)

    def varsayilan_kategori_geri_yukle(
        self, kategori_id: int
    ) -> VarsayilanKategoriCikti:
        """Arşivlenmiş varsayılan kategoriyi yeniden kullanıma açar."""
        kategori = self._varsayilan_kategori_getir(kategori_id)
        if not kategori.arsivlendi_mi:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bu varsayılan kategori zaten aktif durumda",
            )
        kategori.arsivlendi_mi = False
        kategori.arsivlenme_zamani = None
        kategori.kalici_silme_zamani = None
        self.db.commit()
        self.db.refresh(kategori)
        return VarsayilanKategoriCikti.model_validate(kategori, from_attributes=True)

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
                .where(
                    KategoriDB.kullanici_id.is_(None),
                    KategoriDB.arsivlendi_mi.is_(False),
                )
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
