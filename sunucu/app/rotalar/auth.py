"""Kayıt ve OAuth2 token giriş rotaları."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ayarlar import get_ayarlar
from app.guvenlik import sifre_dogrula, sifre_ozetle, token_uret
from app.hiz_siniri import giris_hiz_sinirlayici
from app.modeller import KullaniciKayitGirdi, ProfilCikti, Token
from app.orm_modeller import HesapDB, KullaniciDB
from app.veritabani import get_db

router = APIRouter(prefix="/auth", tags=["auth"])


def _simdi_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@router.post("/kayit", response_model=ProfilCikti, status_code=status.HTTP_201_CREATED)
def auth_kayit(
    veri: KullaniciKayitGirdi, db: Session = Depends(get_db)
) -> ProfilCikti:
    """Yeni bir standart `kullanici` hesabı oluşturur (e-posta alınmaz).

    `ilk_hesap` alanı sağlanırsa kullanıcı ve ilk finans hesabı tek transaction
    içinde atomik olarak kaydedilir.
    """
    simdi = _simdi_iso()
    yeni_kullanici = KullaniciDB(
        kullanici_adi=veri.kullanici_adi,
        ad=veri.ad,
        soyad=veri.soyad,
        sifre_ozeti=sifre_ozetle(veri.sifre),
        rol="kullanici",
        olusturma_zamani=simdi,
        guncelleme_zamani=simdi,
    )
    db.add(yeni_kullanici)
    try:
        db.flush()
        aktif_hesap_sayisi = 0
        if veri.ilk_hesap is not None:
            ilk_hesap = HesapDB(
                kullanici_id=yeni_kullanici.id,
                ad=veri.ilk_hesap.ad,
                tur=veri.ilk_hesap.tur,
                acilis_kurus=veri.ilk_hesap.acilis_kurus,
                kredi_limiti_kurus=veri.ilk_hesap.kredi_limiti_kurus,
                olusturma_zamani=simdi,
            )
            db.add(ilk_hesap)
            aktif_hesap_sayisi = 1
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bu kullanıcı adı zaten kayıtlı",
        ) from None

    db.refresh(yeni_kullanici)
    return ProfilCikti(
        id=yeni_kullanici.id,
        kullanici_adi=yeni_kullanici.kullanici_adi,
        ad=yeni_kullanici.ad,
        soyad=yeni_kullanici.soyad,
        rol="kullanici",
        olusturma_zamani=yeni_kullanici.olusturma_zamani,
        guncelleme_zamani=yeni_kullanici.guncelleme_zamani,
        aktif_hesap_sayisi=aktif_hesap_sayisi,
        ilk_kurulum_tamam=aktif_hesap_sayisi > 0,
    )


@router.post("/token", response_model=Token)
def auth_token(
    request: Request,
    form_verisi: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
) -> Token:
    """OAuth2 password akışıyla kimlik doğrulayıp Bearer JWT üretir (hız sınırlı)."""
    ayarlar = get_ayarlar()
    istemci_ip = request.client.host if request.client else "bilinmiyor"
    bekleme = giris_hiz_sinirlayici.kontrol_et(
        istemci_ip,
        form_verisi.username,
        max_deneme=ayarlar.hiz_siniri_max_deneme,
        pencere_saniye=ayarlar.hiz_siniri_pencere_saniye,
    )
    if bekleme is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Çok fazla başarısız giriş denemesi. Lütfen daha sonra tekrar deneyin.",
            headers={"Retry-After": str(bekleme)},
        )

    kimlik_hatasi = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Kullanıcı adı ya da şifre hatalı",
        headers={"WWW-Authenticate": "Bearer"},
    )
    stmt = select(KullaniciDB).where(
        KullaniciDB.kullanici_adi == form_verisi.username
    )
    kullanici = db.execute(stmt).scalar_one_or_none()
    if kullanici is None or not sifre_dogrula(
        form_verisi.password, kullanici.sifre_ozeti
    ):
        giris_hiz_sinirlayici.basarisiz_kaydet(
            istemci_ip,
            form_verisi.username,
            pencere_saniye=ayarlar.hiz_siniri_pencere_saniye,
        )
        raise kimlik_hatasi

    giris_hiz_sinirlayici.basarili_temizle(istemci_ip, form_verisi.username)
    return Token(access_token=token_uret(kullanici))
