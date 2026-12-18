"""Gider kategorilerine odaklı aylık bütçe rotaları."""

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.bagimliliklar import kullanici_gerekli
from app.modeller import ButceCikti, ButceGuncelleGirdi, ButceOlusturGirdi
from app.orm_modeller import KullaniciDB
from app.servisler.butce_servisi import ButceServisi
from app.veritabani import get_db

router = APIRouter(prefix="/butceler", tags=["butceler"])


def _butce_servisi(
    kullanici: KullaniciDB = Depends(kullanici_gerekli),
    db: Session = Depends(get_db),
) -> ButceServisi:
    return ButceServisi(db, kullanici_id=kullanici.id)


@router.get("", response_model=list[ButceCikti])
def butceleri_listele(
    ay: str = Query(..., min_length=1, max_length=20),
    servis: ButceServisi = Depends(_butce_servisi),
) -> list[ButceCikti]:
    return servis.listele(ay)


@router.post("", response_model=ButceCikti, status_code=status.HTTP_201_CREATED)
def butce_olustur(
    veri: ButceOlusturGirdi,
    servis: ButceServisi = Depends(_butce_servisi),
) -> ButceCikti:
    return servis.olustur(veri)


@router.put("/{butce_id}", response_model=ButceCikti)
def butce_guncelle(
    butce_id: int,
    veri: ButceGuncelleGirdi,
    servis: ButceServisi = Depends(_butce_servisi),
) -> ButceCikti:
    return servis.guncelle(butce_id, veri)


@router.delete("/{butce_id}", status_code=status.HTTP_204_NO_CONTENT)
def butce_sil(
    butce_id: int,
    servis: ButceServisi = Depends(_butce_servisi),
) -> Response:
    servis.sil(butce_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
