"""Kategori CRUD, 30 günlük kişisel arşiv, geri yükleme ve bağlı kayıt görüntüleme rotaları."""

from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.bagimliliklar import kullanici_gerekli
from app.modeller import (
    KategoriBagliKayitOzetiCikti,
    KategoriCikti,
    KategoriGuncelleGirdi,
    KategoriOlusturGirdi,
)
from app.orm_modeller import KullaniciDB
from app.servisler.kategori_servisi import KategoriDurumFiltresi, KategoriServisi
from app.veritabani import get_db

router = APIRouter(prefix="/kategoriler", tags=["kategoriler"])


def _kategori_servisi(
    kullanici: KullaniciDB = Depends(kullanici_gerekli),
    db: Session = Depends(get_db),
) -> KategoriServisi:
    return KategoriServisi(db, kullanici_id=kullanici.id)


@router.get("", response_model=list[KategoriCikti])
def kategorileri_listele(
    durum: KategoriDurumFiltresi = Query(default="aktif"),
    tur: Literal["gelir", "gider"] | None = Query(default=None),
    servis: KategoriServisi = Depends(_kategori_servisi),
) -> list[KategoriCikti]:
    return servis.listele(durum=durum, tur=tur)


@router.post("", response_model=KategoriCikti, status_code=status.HTTP_201_CREATED)
def kategori_olustur(
    veri: KategoriOlusturGirdi,
    servis: KategoriServisi = Depends(_kategori_servisi),
) -> KategoriCikti:
    return servis.olustur(veri)


@router.put("/{kategori_id}", response_model=KategoriCikti)
def kategori_guncelle(
    kategori_id: int,
    veri: KategoriGuncelleGirdi,
    servis: KategoriServisi = Depends(_kategori_servisi),
) -> KategoriCikti:
    return servis.guncelle(kategori_id, veri)


@router.delete("/{kategori_id}", response_model=KategoriCikti)
def kategori_arsivle(
    kategori_id: int,
    servis: KategoriServisi = Depends(_kategori_servisi),
) -> KategoriCikti:
    """Kişisel kategoriyi 30 gün arşivler; tamamlanmış işlemler korunur."""
    return servis.arsivle(kategori_id)


@router.post("/{kategori_id}/geri-yukle", response_model=KategoriCikti)
def kategori_geri_yukle(
    kategori_id: int,
    servis: KategoriServisi = Depends(_kategori_servisi),
) -> KategoriCikti:
    return servis.geri_yukle(kategori_id)


@router.get("/{kategori_id}/bagli-kayitlar", response_model=KategoriBagliKayitOzetiCikti)
def kategori_bagli_kayitlar(
    kategori_id: int,
    servis: KategoriServisi = Depends(_kategori_servisi),
) -> KategoriBagliKayitOzetiCikti:
    return servis.bagli_kayitlari_getir(kategori_id)
