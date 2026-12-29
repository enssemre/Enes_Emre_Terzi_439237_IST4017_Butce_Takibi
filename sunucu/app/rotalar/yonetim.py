"""Yönetici rotaları — varsayılan kategoriler ve anonim sayısal özetler."""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.bagimliliklar import yonetici_gerekli
from app.modeller import (
    VarsayilanKategoriCikti,
    VarsayilanKategoriGirdi,
    YonetimOzetiCikti,
)
from app.servisler.yonetim_servisi import YonetimServisi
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
    servis: YonetimServisi = Depends(_yonetim_servisi),
) -> list[VarsayilanKategoriCikti]:
    return servis.varsayilan_kategorileri_listele()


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


@router.delete("/kategoriler/{kategori_id}", status_code=status.HTTP_204_NO_CONTENT)
def varsayilan_kategori_sil(
    kategori_id: int,
    servis: YonetimServisi = Depends(_yonetim_servisi),
) -> Response:
    """Kullanılmayan varsayılan kategoriyi siler; kullanımda ise 409 döner."""
    servis.varsayilan_kategori_sil(kategori_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/ozet", response_model=YonetimOzetiCikti)
def anonim_ozet_getir(
    servis: YonetimServisi = Depends(_yonetim_servisi),
) -> YonetimOzetiCikti:
    return servis.anonim_ozet_getir()
