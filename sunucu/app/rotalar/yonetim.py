"""Yönetici rotaları — varsayılan kategoriler (arşiv/geri yükleme) ve anonim özet."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.bagimliliklar import yonetici_gerekli
from app.modeller import (
    VarsayilanKategoriCikti,
    VarsayilanKategoriGirdi,
    YonetimOzetiCikti,
)
from app.servisler.yonetim_servisi import VarsayilanKategoriDurumu, YonetimServisi
from app.veritabani import get_db

router = APIRouter(
    prefix="/yonetim",
    tags=["yonetim"],
    dependencies=[Depends(yonetici_gerekli)],
)


def _yonetim_servisi(db: Session = Depends(get_db)) -> YonetimServisi:
    return YonetimServisi(db)


@router.get("/kategoriler", response_model=list[VarsayilanKategoriCikti])
def varsayilan_kategorileri_listele(
    durum: VarsayilanKategoriDurumu = Query(default="tumu"),
    servis: YonetimServisi = Depends(_yonetim_servisi),
) -> list[VarsayilanKategoriCikti]:
    return servis.varsayilan_kategorileri_listele(durum=durum)


@router.post(
    "/kategoriler",
    response_model=VarsayilanKategoriCikti,
    status_code=status.HTTP_201_CREATED,
)
def varsayilan_kategori_ekle(
    veri: VarsayilanKategoriGirdi,
    servis: YonetimServisi = Depends(_yonetim_servisi),
) -> VarsayilanKategoriCikti:
    return servis.varsayilan_kategori_ekle(veri)


@router.put("/kategoriler/{kategori_id}", response_model=VarsayilanKategoriCikti)
def varsayilan_kategori_guncelle(
    kategori_id: int,
    veri: VarsayilanKategoriGirdi,
    servis: YonetimServisi = Depends(_yonetim_servisi),
) -> VarsayilanKategoriCikti:
    return servis.varsayilan_kategori_guncelle(kategori_id, veri)


@router.delete("/kategoriler/{kategori_id}", response_model=VarsayilanKategoriCikti)
def varsayilan_kategori_arsivle(
    kategori_id: int,
    servis: YonetimServisi = Depends(_yonetim_servisi),
) -> VarsayilanKategoriCikti:
    """Varsayılan kategoriyi kalıcı silmek yerine geçmişi koruyarak arşivler."""
    return servis.varsayilan_kategori_arsivle(kategori_id)


@router.post(
    "/kategoriler/{kategori_id}/geri-yukle",
    response_model=VarsayilanKategoriCikti,
)
def varsayilan_kategori_geri_yukle(
    kategori_id: int,
    servis: YonetimServisi = Depends(_yonetim_servisi),
) -> VarsayilanKategoriCikti:
    """Arşivlenmiş varsayılan kategoriyi yeniden kullanıma açar."""
    return servis.varsayilan_kategori_geri_yukle(kategori_id)


@router.get("/ozet", response_model=YonetimOzetiCikti)
def anonim_ozet_getir(
    servis: YonetimServisi = Depends(_yonetim_servisi),
) -> YonetimOzetiCikti:
    return servis.anonim_ozet_getir()
