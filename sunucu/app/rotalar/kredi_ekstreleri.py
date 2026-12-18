"""Kredi kartı ekstresi, ödeme ve dönem faizi rotaları."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.bagimliliklar import kullanici_gerekli
from app.modeller import (
    KrediEkstreCikti,
    KrediEkstreDetayCikti,
    KrediEkstreGuncelleGirdi,
    KrediEkstreOlusturGirdi,
    KrediFaizDevirCikti,
    KrediOdemeCikti,
    KrediOdemeGirdi,
)
from app.orm_modeller import KullaniciDB
from app.servisler.kredi_servisi import KrediServisi
from app.veritabani import get_db

router = APIRouter(prefix="/kredi-ekstreleri", tags=["kredi-ekstreleri"])


def _kredi_servisi(
    kullanici: KullaniciDB = Depends(kullanici_gerekli),
    db: Session = Depends(get_db),
) -> KrediServisi:
    return KrediServisi(db, kullanici_id=kullanici.id)


@router.get("", response_model=list[KrediEkstreCikti])
def kredi_ekstrelerini_listele(
    kredi_hesap_id: int | None = Query(default=None, gt=0),
    servis: KrediServisi = Depends(_kredi_servisi),
) -> list[KrediEkstreCikti]:
    return servis.listele(kredi_hesap_id=kredi_hesap_id)


@router.post("", response_model=KrediEkstreCikti, status_code=status.HTTP_201_CREATED)
def kredi_ekstresi_olustur(
    veri: KrediEkstreOlusturGirdi,
    servis: KrediServisi = Depends(_kredi_servisi),
) -> KrediEkstreCikti:
    return servis.olustur(veri)


@router.get("/{ekstre_id}", response_model=KrediEkstreDetayCikti)
def kredi_ekstresi_detayi(
    ekstre_id: int,
    servis: KrediServisi = Depends(_kredi_servisi),
) -> KrediEkstreDetayCikti:
    return servis.detay_getir(ekstre_id)


@router.put("/{ekstre_id}", response_model=KrediEkstreCikti)
def kredi_ekstresi_guncelle(
    ekstre_id: int,
    veri: KrediEkstreGuncelleGirdi,
    servis: KrediServisi = Depends(_kredi_servisi),
) -> KrediEkstreCikti:
    return servis.guncelle(ekstre_id, veri)


@router.post(
    "/{ekstre_id}/odeme",
    response_model=KrediOdemeCikti,
    status_code=status.HTTP_201_CREATED,
)
def kredi_ekstresi_ode(
    ekstre_id: int,
    veri: KrediOdemeGirdi,
    servis: KrediServisi = Depends(_kredi_servisi),
) -> KrediOdemeCikti:
    return servis.odeme_yap(ekstre_id, veri)


@router.post("/{ekstre_id}/faiz-uygula", response_model=KrediFaizDevirCikti)
def kredi_ekstresi_faiz_uygula(
    ekstre_id: int,
    servis: KrediServisi = Depends(_kredi_servisi),
) -> KrediFaizDevirCikti:
    return servis.faiz_uygula(ekstre_id)
