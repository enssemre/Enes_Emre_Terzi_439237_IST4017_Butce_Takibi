"""FastAPI uygulama giriş noktası ve yaşam döngüsü (günlükleme + güvenli şema geçişi)."""

import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import orm_modeller  # noqa: F401  (ORM modellerinin Base.metadata'ya kaydı için)
from app.ara_katmanlar import (
    GENEL_500_MESAJI,
    GovdeBoyutuSiniriAraKatmani,
    GuvenlikVeGunlukAraKatmani,
    gunluklemeyi_yapilandir,
    guvenlik_basliklari_olustur,
)
from app.ayarlar import get_ayarlar
from app.modeller import SaglikCikti
from app.rotalar import (
    auth,
    butceler,
    csv_aktarim,
    hesaplar,
    islemler,
    kategoriler,
    profil,
    raporlar,
    tekrarlayan_islemler,
    yonetim,
)
from app.sema_gecisi import sqlite_semasini_guncelle
from app.tekrarlayan_gorev import (
    tekrarlayan_kontrol_dongusu,
    tum_otomatik_tekrarlayanlari_isle,
)
from app.veritabani import Base, SessionLocal, engine

logger = logging.getLogger("butce.tekrarlayan")


@asynccontextmanager
async def yasam_dongusu(uygulama: FastAPI):
    """Başlangıçta günlüklemeyi, şema geçişini ve otomatik E5 görevini çalıştırır."""
    gunluklemeyi_yapilandir()
    Base.metadata.create_all(engine)
    sqlite_semasini_guncelle(engine)

    session_fabrikasi = getattr(uygulama.state, "session_fabrikasi", None) or SessionLocal
    aralik = getattr(uygulama.state, "tekrarlayan_kontrol_aralik_saniye", None)
    if aralik is None:
        aralik = get_ayarlar().tekrarlayan_kontrol_aralik_saniye

    try:
        tum_otomatik_tekrarlayanlari_isle(session_fabrikasi)
    except Exception as exc:
        logger.warning(
            "Başlangıç otomatik tekrarlayan kontrolü tamamlanamadı: hata_turu=%s",
            type(exc).__name__,
        )

    gorev = asyncio.create_task(
        tekrarlayan_kontrol_dongusu(session_fabrikasi, float(aralik))
    )
    try:
        yield
    finally:
        gorev.cancel()
        with suppress(asyncio.CancelledError):
            await gorev


gunluklemeyi_yapilandir()

app = FastAPI(
    title="IST4017 Proje 5 — Kişisel Bütçe Takibi API",
    version="1.0.0",
    lifespan=yasam_dongusu,
)

# Ara katman sırası (içten dışa): Gövde sınırı -> CORS -> Güvenlik başlıkları & JSON günlük.
app.add_middleware(GovdeBoyutuSiniriAraKatmani)

# Geliştirme ve üretim origin'leri `.env` üzerinden yönetilir; "*" kullanılmaz.
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_ayarlar().cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Toplam-Kayit", "Content-Disposition", "Retry-After"],
)

app.add_middleware(GuvenlikVeGunlukAraKatmani)


@app.exception_handler(Exception)
async def genel_hata_yakalayici(_request: Request, _exc: Exception) -> JSONResponse:
    """Yakalanmayan sunucu hatalarında teknik ayrıntı sızdırmadan genel 500 döner."""
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": GENEL_500_MESAJI},
        headers=guvenlik_basliklari_olustur(get_ayarlar().hsts_etkin),
    )


@app.get("/", response_model=SaglikCikti, tags=["sistem"])
def kok_rota() -> SaglikCikti:
    """API servisinin ayakta olduğunu doğrulayan sağlık uç noktası."""
    return SaglikCikti(
        durum="hazir",
        uygulama="IST4017 Kişisel Bütçe Takibi API",
        surum="1.0.0",
        mesaj="Kişisel Bütçe Takibi API çalışıyor",
    )


app.include_router(auth.router)
app.include_router(profil.router)
app.include_router(hesaplar.router)
app.include_router(kategoriler.router)
app.include_router(butceler.router)
app.include_router(islemler.router)
app.include_router(csv_aktarim.router)
app.include_router(tekrarlayan_islemler.router)
app.include_router(raporlar.router)
app.include_router(yonetim.router)
