"""Aylık kategori toplamları (E3) rapor rotaları."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.bagimliliklar import kullanici_gerekli
from app.modeller import AylikKategoriRaporCikti, GenelBakisCikti
from app.orm_modeller import KullaniciDB
from app.servisler.rapor_servisi import RaporServisi
from app.veritabani import get_db

router = APIRouter(prefix="/raporlar", tags=["raporlar"])


def _rapor_servisi(
    kullanici: KullaniciDB = Depends(kullanici_gerekli),
    db: Session = Depends(get_db),
) -> RaporServisi:
    return RaporServisi(db, kullanici_id=kullanici.id)


@router.get("/aylik-kategoriler", response_model=AylikKategoriRaporCikti)
def aylik_kategoriler_raporu(
    ay: str = Query(..., min_length=1, max_length=20),
    servis: RaporServisi = Depends(_rapor_servisi),
) -> AylikKategoriRaporCikti:
    return servis.aylik_kategori_toplamlari(ay)


@router.get("/genel-bakis", response_model=GenelBakisCikti)
def genel_bakis_raporu(
    ay: str = Query(..., min_length=1, max_length=20),
    servis: RaporServisi = Depends(_rapor_servisi),
) -> GenelBakisCikti:
    return servis.genel_bakis_getir(ay)
