"""Finans hesapları CRUD, sunucu bakiye/özet, arşivleme ve geri yükleme rotaları."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.bagimliliklar import kullanici_gerekli
from app.modeller import (
    HesapCikti,
    HesapGuncelleGirdi,
    HesapIslemGecmisiCikti,
    HesapOlusturGirdi,
    HesapOzetiCikti,
    TopluArsivleCikti,
    TopluArsivleGirdi,
)
from app.orm_modeller import KullaniciDB
from app.servisler.hesap_servisi import HesapDurumFiltresi, HesapServisi
from app.veritabani import get_db

router = APIRouter(prefix="/hesaplar", tags=["hesaplar"])


def _hesap_servisi(
    kullanici: KullaniciDB = Depends(kullanici_gerekli),
    db: Session = Depends(get_db),
) -> HesapServisi:
    return HesapServisi(db, kullanici_id=kullanici.id)


@router.get("", response_model=list[HesapCikti])
def hesaplari_listele(
    durum: HesapDurumFiltresi = Query(default="aktif"),
    servis: HesapServisi = Depends(_hesap_servisi),
) -> list[HesapCikti]:
    return servis.listele(durum=durum)


@router.post("", response_model=HesapCikti, status_code=status.HTTP_201_CREATED)
def hesap_olustur(
    veri: HesapOlusturGirdi,
    servis: HesapServisi = Depends(_hesap_servisi),
) -> HesapCikti:
    return servis.olustur(veri)


@router.get("/ozet", response_model=HesapOzetiCikti)
def hesap_ozeti(servis: HesapServisi = Depends(_hesap_servisi)) -> HesapOzetiCikti:
    return servis.ozet_getir()


@router.post("/toplu-arsivle", response_model=TopluArsivleCikti)
def hesaplari_toplu_arsivle(
    veri: TopluArsivleGirdi,
    servis: HesapServisi = Depends(_hesap_servisi),
) -> TopluArsivleCikti:
    return servis.toplu_arsivle(veri)


@router.get("/{hesap_id}", response_model=HesapCikti)
def hesap_detay(
    hesap_id: int,
    servis: HesapServisi = Depends(_hesap_servisi),
) -> HesapCikti:
    return servis.detay_getir(hesap_id)


@router.put("/{hesap_id}", response_model=HesapCikti)
def hesap_guncelle(
    hesap_id: int,
    veri: HesapGuncelleGirdi,
    servis: HesapServisi = Depends(_hesap_servisi),
) -> HesapCikti:
    return servis.guncelle(hesap_id, veri)


@router.delete("/{hesap_id}", response_model=HesapCikti)
def hesap_arsivle(
    hesap_id: int,
    servis: HesapServisi = Depends(_hesap_servisi),
) -> HesapCikti:
    """Hesabı hemen silmek yerine 30 gün arşivler; süre sonunda kalıcı silinir."""
    return servis.arsivle(hesap_id)


@router.post("/{hesap_id}/geri-yukle", response_model=HesapCikti)
def hesap_geri_yukle(
    hesap_id: int,
    servis: HesapServisi = Depends(_hesap_servisi),
) -> HesapCikti:
    return servis.geri_yukle(hesap_id)


@router.get("/{hesap_id}/islemler", response_model=list[HesapIslemGecmisiCikti])
def hesap_gecmis_islemler(
    hesap_id: int,
    servis: HesapServisi = Depends(_hesap_servisi),
) -> list[HesapIslemGecmisiCikti]:
    return servis.gecmis_islemleri_listele(hesap_id)
