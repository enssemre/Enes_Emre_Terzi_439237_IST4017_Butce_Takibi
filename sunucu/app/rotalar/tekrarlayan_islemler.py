"""E5 tekrarlayan işlem şablonları, vade bildirimleri, dönem onay ve atlama rotaları."""

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.bagimliliklar import kullanici_gerekli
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
from app.orm_modeller import KullaniciDB
from app.servisler.tekrarlayan_servisi import (
    TekrarlayanDurumFiltresi,
    TekrarlayanServisi,
)
from app.veritabani import get_db

router = APIRouter(prefix="/tekrarlayan-islemler", tags=["tekrarlayan-islemler"])


def _tekrarlayan_servisi(
    kullanici: KullaniciDB = Depends(kullanici_gerekli),
    db: Session = Depends(get_db),
) -> TekrarlayanServisi:
    return TekrarlayanServisi(db, kullanici_id=kullanici.id)


@router.get("", response_model=list[TekrarlayanCikti])
def tekrarlayanlari_listele(
    durum: TekrarlayanDurumFiltresi = Query(default="tumu"),
    servis: TekrarlayanServisi = Depends(_tekrarlayan_servisi),
) -> list[TekrarlayanCikti]:
    return servis.listele(durum=durum)


@router.get("/vadesi-gelenler", response_model=list[VadesiGelenTekrarlayanCikti])
def vadesi_gelenleri_listele(
    servis: TekrarlayanServisi = Depends(_tekrarlayan_servisi),
) -> list[VadesiGelenTekrarlayanCikti]:
    return servis.vadesi_gelenleri_listele()


@router.post("", response_model=TekrarlayanCikti, status_code=status.HTTP_201_CREATED)
def tekrarlayan_olustur(
    veri: TekrarlayanOlusturGirdi,
    servis: TekrarlayanServisi = Depends(_tekrarlayan_servisi),
) -> TekrarlayanCikti:
    return servis.olustur(veri)


@router.put("/{sablon_id}", response_model=TekrarlayanCikti)
def tekrarlayan_guncelle(
    sablon_id: int,
    veri: TekrarlayanGuncelleGirdi,
    servis: TekrarlayanServisi = Depends(_tekrarlayan_servisi),
) -> TekrarlayanCikti:
    return servis.guncelle(sablon_id, veri)


@router.patch("/{sablon_id}/durum", response_model=TekrarlayanCikti)
def tekrarlayan_durum_guncelle(
    sablon_id: int,
    veri: TekrarlayanDurumGirdi,
    servis: TekrarlayanServisi = Depends(_tekrarlayan_servisi),
) -> TekrarlayanCikti:
    return servis.durum_guncelle(sablon_id, veri)


@router.delete("/{sablon_id}", status_code=status.HTTP_204_NO_CONTENT)
def tekrarlayan_sil(
    sablon_id: int,
    servis: TekrarlayanServisi = Depends(_tekrarlayan_servisi),
) -> Response:
    servis.sil(sablon_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{sablon_id}/onayla",
    response_model=TekrarlayanOnayCikti,
    status_code=status.HTTP_201_CREATED,
)
def tekrarlayan_onayla(
    sablon_id: int,
    veri: TekrarlayanDonemIslemGirdi,
    servis: TekrarlayanServisi = Depends(_tekrarlayan_servisi),
) -> TekrarlayanOnayCikti:
    return servis.onayla(sablon_id, veri)


@router.post("/{sablon_id}/atla", response_model=TekrarlayanAtlaCikti)
def tekrarlayan_atla(
    sablon_id: int,
    veri: TekrarlayanDonemIslemGirdi,
    servis: TekrarlayanServisi = Depends(_tekrarlayan_servisi),
) -> TekrarlayanAtlaCikti:
    return servis.atla(sablon_id, veri)
