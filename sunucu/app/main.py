"""FastAPI uygulama giriş noktası ve yaşam döngüsü (şema geçişi + arşiv temizleyici)."""

import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import orm_modeller  # noqa: F401  (ORM modellerinin Base.metadata'ya kaydı için)
from app.arka_plan import arsiv_temizlik_dongusu, arsiv_temizlik_turu_calistir
from app.ayarlar import get_ayarlar
from app.modeller import SaglikCikti
from app.rotalar import (
    auth,
    butceler,
    csv_aktarim,
    hesaplar,
    islemler,
    kategoriler,
    kredi_ekstreleri,
    profil,
    raporlar,
    tekrarlayan_islemler,
    yonetim,
)
from app.sema_gecisi import sqlite_semasini_guncelle
from app.veritabani import Base, SessionLocal, engine


@asynccontextmanager
async def yasam_dongusu(uygulama: FastAPI):
    """Başlangıçta güvenli şema geçişini, ilk arşiv temizliğini ve periyodik görevi yönetir."""
    Base.metadata.create_all(engine)
    sqlite_semasini_guncelle(engine)

    session_fabrikasi = getattr(uygulama.state, "session_fabrikasi", None) or SessionLocal
    aralik_saniye = (
        getattr(uygulama.state, "arsiv_temizlik_aralik_saniye", None)
        or get_ayarlar().arsiv_temizlik_aralik_saniye
    )

    # Uygulama kapalıyken süresi dolmuş kişisel arşivler başlangıçta bir kez temizlenir.
    await asyncio.to_thread(arsiv_temizlik_turu_calistir, session_fabrikasi)

    temizlik_gorevi = asyncio.create_task(
        arsiv_temizlik_dongusu(session_fabrikasi, aralik_saniye)
    )
    uygulama.state.arsiv_temizlik_gorevi = temizlik_gorevi
    try:
        yield
    finally:
        temizlik_gorevi.cancel()
        with suppress(asyncio.CancelledError):
            await temizlik_gorevi


app = FastAPI(
    title="IST4017 Proje 5 — Kişisel Bütçe Takibi API",
    version="0.7.0",
    lifespan=yasam_dongusu,
)

# Geliştirme ve üretim origin'leri `.env` üzerinden yönetilir; "*" kullanılmaz.
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_ayarlar().cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Toplam-Kayit", "Content-Disposition"],
)


@app.get("/", response_model=SaglikCikti, tags=["sistem"])
def kok_rota() -> SaglikCikti:
    """API servisinin ayakta olduğunu doğrulayan sağlık uç noktası."""
    return SaglikCikti(
        durum="hazir",
        uygulama="IST4017 Kişisel Bütçe Takibi API",
        surum="0.7.0",
        mesaj="Kişisel Bütçe Takibi API çalışıyor",
    )


app.include_router(auth.router)
app.include_router(profil.router)
app.include_router(hesaplar.router)
app.include_router(kredi_ekstreleri.router)
app.include_router(kategoriler.router)
app.include_router(butceler.router)
app.include_router(islemler.router)
app.include_router(csv_aktarim.router)
app.include_router(tekrarlayan_islemler.router)
app.include_router(raporlar.router)
app.include_router(yonetim.router)
