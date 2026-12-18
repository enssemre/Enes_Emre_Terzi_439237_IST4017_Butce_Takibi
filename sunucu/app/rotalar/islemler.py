"""Süzgeçli ve sayfalı işlem CRUD rotaları."""

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.bagimliliklar import kullanici_gerekli
from app.modeller import (
    IslemCikti,
    IslemGuncelleGirdi,
    IslemOlusturGirdi,
    IslemTuru,
)
from app.orm_modeller import KullaniciDB
from app.servisler.islem_servisi import IslemServisi
from app.veritabani import get_db

router = APIRouter(prefix="/islemler", tags=["islemler"])


def _islem_servisi(
    kullanici: KullaniciDB = Depends(kullanici_gerekli),
    db: Session = Depends(get_db),
) -> IslemServisi:
    return IslemServisi(db, kullanici_id=kullanici.id)


@router.get("", response_model=list[IslemCikti])
def islemleri_listele(
    response: Response,
    baslangic: str | None = Query(default=None),
    bitis: str | None = Query(default=None),
    hesap_id: int | None = Query(default=None, alias="hesapId", gt=0),
    kategori_id: int | None = Query(default=None, alias="kategoriId", gt=0),
    tur: IslemTuru | None = Query(default=None),
    sayfa: int = Query(default=1, ge=1),
    boyut: int = Query(default=20, ge=1, le=100),
    servis: IslemServisi = Depends(_islem_servisi),
) -> list[IslemCikti]:
    kayitlar, toplam = servis.listele(
        baslangic=baslangic,
        bitis=bitis,
        hesap_id=hesap_id,
        kategori_id=kategori_id,
        tur=tur,
        sayfa=sayfa,
        boyut=boyut,
    )
    response.headers["X-Toplam-Kayit"] = str(toplam)
    return kayitlar


@router.post("", response_model=IslemCikti, status_code=status.HTTP_201_CREATED)
def islem_olustur(
    veri: IslemOlusturGirdi,
    servis: IslemServisi = Depends(_islem_servisi),
) -> IslemCikti:
    return servis.olustur(veri)


@router.get("/{islem_id}", response_model=IslemCikti)
def islem_detay(
    islem_id: int,
    servis: IslemServisi = Depends(_islem_servisi),
) -> IslemCikti:
    return servis.detay_getir(islem_id)


@router.put("/{islem_id}", response_model=IslemCikti)
def islem_guncelle(
    islem_id: int,
    veri: IslemGuncelleGirdi,
    servis: IslemServisi = Depends(_islem_servisi),
) -> IslemCikti:
    return servis.guncelle(islem_id, veri)


@router.delete("/{islem_id}", status_code=status.HTTP_204_NO_CONTENT)
def islem_sil(
    islem_id: int,
    servis: IslemServisi = Depends(_islem_servisi),
) -> Response:
    servis.sil(islem_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
