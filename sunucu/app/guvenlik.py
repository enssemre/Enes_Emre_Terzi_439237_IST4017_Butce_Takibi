"""Şifre özetleme (`bcrypt`) ve JWT üretim/doğrulama (`PyJWT`) yardımcıları.

`passlib` ve `python-jose` yasaklı alternatifler olduğu için doğrudan `bcrypt`
ve `PyJWT` kullanılır.
"""

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.ayarlar import get_ayarlar
from app.orm_modeller import KullaniciDB


def sifre_ozetle(sifre: str) -> str:
    """Düz metin şifreyi `bcrypt` ile tuzlayıp özetler (en fazla 72 UTF-8 bayt)."""
    sifre_bayt = sifre.encode("utf-8")
    if len(sifre_bayt) > 72:
        raise ValueError("Şifre en fazla 72 bayt olabilir")
    ozet = bcrypt.hashpw(sifre_bayt, bcrypt.gensalt())
    return ozet.decode("utf-8")


def sifre_dogrula(sifre: str, ozet: str) -> bool:
    """Girilen şifreyi kayıtlı `bcrypt` özeti ile zaman-sabit karşılaştırır."""
    sifre_bayt = sifre.encode("utf-8")
    if len(sifre_bayt) > 72:
        return False
    return bcrypt.checkpw(sifre_bayt, ozet.encode("utf-8"))


def token_uret(kullanici: KullaniciDB) -> str:
    """Kullanıcının kimliğini (`sub`) ve rolünü (`rol`) taşıyan süreli JWT üretir."""
    ayarlar = get_ayarlar()
    simdi = datetime.now(timezone.utc)
    payload = {
        "sub": str(kullanici.id),
        "rol": kullanici.rol,
        "exp": simdi + timedelta(minutes=ayarlar.access_token_expire_minutes),
    }
    return jwt.encode(payload, ayarlar.secret_key, algorithm=ayarlar.algorithm)


def token_dogrula(token: str) -> dict:
    """JWT imzasını ve geçerlilik süresini doğrular."""
    ayarlar = get_ayarlar()
    return jwt.decode(token, ayarlar.secret_key, algorithms=[ayarlar.algorithm])
