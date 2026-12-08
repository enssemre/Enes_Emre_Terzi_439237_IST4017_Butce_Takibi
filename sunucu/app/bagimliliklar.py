"""Rota fonksiyonlarına enjekte edilen kimlik doğrulama ve rol bağımlılıkları."""

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.guvenlik import token_dogrula
from app.orm_modeller import KullaniciDB
from app.veritabani import get_db

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> KullaniciDB:
    """`Authorization: Bearer <token>` başlığını doğrular ve aktif kullanıcıyı döner.

    Token geçersizse, süresi dolmuşsa veya kullanıcı profili silinmişse 401 döner.
    """
    kimlik_hatasi = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Kimlik doğrulanamadı",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = token_dogrula(token)
        kullanici_id = int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise kimlik_hatasi from None

    kullanici = db.get(KullaniciDB, kullanici_id)
    if kullanici is None:
        raise kimlik_hatasi
    return kullanici


def yonetici_gerekli(
    kullanici: KullaniciDB = Depends(get_current_user),
) -> KullaniciDB:
    """Yalnızca `yonetici` rolündeki kullanıcıların erişebileceği rotaları korur."""
    if kullanici.rol != "yonetici":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bu işlem için yönetici yetkisi gerekir",
        )
    return kullanici


def kullanici_gerekli(
    kullanici: KullaniciDB = Depends(get_current_user),
) -> KullaniciDB:
    """Yalnızca standart `kullanici` rolüne açık kişisel finans rotalarını korur."""
    if kullanici.rol != "kullanici":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bu işlem yalnızca standart kullanıcılar içindir",
        )
    return kullanici
