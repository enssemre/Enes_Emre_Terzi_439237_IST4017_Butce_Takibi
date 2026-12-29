"""Uygulama ayarları — `.env` dosyasından ve ortam değişkenlerinden tip doğrulamalı okuma.

Gizli değerler (`SECRET_KEY`) kaynak koda gömülmez; `.env` dosyası `.gitignore` ile
korunur ve depoda yalnızca `.env.example` yer alır.
"""

from functools import lru_cache
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Ayarlar(BaseSettings):
    """`.env` dosyasından veya ortam değişkenlerinden yüklenen yapılandırma."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    secret_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    veritabani_url: str = "sqlite:///butce.db"

    # Virgülle ayrılmış düz metni JSON dizisine gerek kalmadan ayrıştırabilmek için
    # NoDecode kullanılır.
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173"]
    hsts_etkin: bool = False
    govde_boyutu_limiti_bayt: int = 1_000_000
    hiz_siniri_max_deneme: int = 5
    hiz_siniri_pencere_saniye: int = 60
    tekrarlayan_kontrol_aralik_saniye: float = 60.0

    @field_validator("cors_origins", mode="before")
    @classmethod
    def cors_origins_virgulle_ayir(cls, deger: str | list[str]) -> list[str]:
        if isinstance(deger, str):
            return [parca.strip() for parca in deger.split(",") if parca.strip()]
        return deger


@lru_cache
def get_ayarlar() -> Ayarlar:
    """Ayarları ilk okumada önbelleğe alır."""
    return Ayarlar()
