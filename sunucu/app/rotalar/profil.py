"""Kullanıcı profili, parola değiştirme, zorunlu ilk hesap ve E1 profil silme rotaları."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.bagimliliklar import get_current_user, kullanici_gerekli
from app.guvenlik import sifre_dogrula, sifre_ozetle
from app.modeller import (
    IlkHesapCikti,
    IlkHesapGirdi,
    MesajCikti,
    ProfilCikti,
    ProfilGuncelleGirdi,
    SifreDegistirGirdi,
)
from app.orm_modeller import HesapDB, KullaniciDB
from app.veritabani import get_db

router = APIRouter(prefix="/profil", tags=["profil"])


def _simdi_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _profil_ciktisi_olustur(db: Session, kullanici: KullaniciDB) -> ProfilCikti:
    aktif_hesap_sayisi = (
        db.scalar(
            select(func.count())
            .select_from(HesapDB)
            .where(
                HesapDB.kullanici_id == kullanici.id,
                HesapDB.arsivlendi_mi.is_(False),
            )
        )
        or 0
    )
    ilk_kurulum_tamam = (
        True if kullanici.rol == "yonetici" else aktif_hesap_sayisi > 0
    )
    return ProfilCikti(
        id=kullanici.id,
        kullanici_adi=kullanici.kullanici_adi,
        ad=kullanici.ad,
        soyad=kullanici.soyad,
        rol=kullanici.rol,  # type: ignore[arg-type]
        olusturma_zamani=kullanici.olusturma_zamani,
        guncelleme_zamani=kullanici.guncelleme_zamani,
        aktif_hesap_sayisi=aktif_hesap_sayisi,
        ilk_kurulum_tamam=ilk_kurulum_tamam,
    )


@router.get("", response_model=ProfilCikti)
def profil_getir(
    kullanici: KullaniciDB = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfilCikti:
    """Giriş yapmış kullanıcının güncel profilini ve ilk kurulum durumunu döner."""
    return _profil_ciktisi_olustur(db, kullanici)


@router.patch("", response_model=ProfilCikti)
def profil_guncelle(
    veri: ProfilGuncelleGirdi,
    kullanici: KullaniciDB = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfilCikti:
    """Kayıt sırasında alınan ad, soyad ve kullanıcı adı bilgilerini günceller."""
    kullanici.ad = veri.ad
    kullanici.soyad = veri.soyad
    kullanici.kullanici_adi = veri.kullanici_adi
    kullanici.guncelleme_zamani = _simdi_iso()
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bu kullanıcı adı başka bir hesap tarafından kullanılıyor",
        ) from None
    db.refresh(kullanici)
    return _profil_ciktisi_olustur(db, kullanici)


@router.patch("/sifre", response_model=MesajCikti)
def sifre_degistir(
    veri: SifreDegistirGirdi,
    kullanici: KullaniciDB = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MesajCikti:
    """Mevcut parolayı doğrulayarak kullanıcının şifresini günceller."""
    if not sifre_dogrula(veri.mevcut_sifre, kullanici.sifre_ozeti):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mevcut şifre hatalı",
        )
    kullanici.sifre_ozeti = sifre_ozetle(veri.yeni_sifre)
    kullanici.guncelleme_zamani = _simdi_iso()
    db.commit()
    return MesajCikti(mesaj="Şifre başarıyla güncellendi")


@router.post(
    "/ilk-hesap",
    response_model=IlkHesapCikti,
    status_code=status.HTTP_201_CREATED,
)
def ilk_hesap_olustur(
    veri: IlkHesapGirdi,
    kullanici: KullaniciDB = Depends(kullanici_gerekli),
    db: Session = Depends(get_db),
) -> IlkHesapCikti:
    """İlk kurulum adımında standart kullanıcı için finans hesabı oluşturur."""
    hesap = HesapDB(
        kullanici_id=kullanici.id,
        ad=veri.ad,
        tur=veri.tur,
        acilis_kurus=veri.acilis_kurus,
        kredi_limiti_kurus=veri.kredi_limiti_kurus,
        olusturma_zamani=_simdi_iso(),
    )
    db.add(hesap)
    db.commit()
    db.refresh(hesap)
    return IlkHesapCikti.model_validate(hesap, from_attributes=True)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def profil_sil(
    kullanici: KullaniciDB = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Kullanıcı profilini ve bağlı tüm kişisel verileri kalıcı olarak siler.

    Uygulama yorumu notu: PDF E1'deki “hesap silinince tüm verinin silinmesi”
    maddesi kesin PDF yorumu olarak değil, raporda açıklanacak bir uygulama
    yorumu olarak kullanıcı profilinin kalıcı silinmesi biçiminde uygulanır.
    Finans hesabı veya kategori silmedeki 30 günlük arşiv politikasından ayrıdır.
    """
    if kullanici.rol == "yonetici":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Yönetici profili bu uç noktadan silinemez",
        )
    db.delete(kullanici)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
