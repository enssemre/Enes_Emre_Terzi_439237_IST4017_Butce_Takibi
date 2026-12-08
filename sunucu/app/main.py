"""FastAPI uygulama giriş noktası."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import orm_modeller  # noqa: F401  (ORM modellerinin Base.metadata'ya kaydı için)
from app.ayarlar import get_ayarlar
from app.modeller import SaglikCikti
from app.rotalar import auth, hesaplar, profil, yonetim
from app.veritabani import Base, engine

app = FastAPI(
    title="IST4017 Proje 5 — Kişisel Bütçe Takibi API",
    version="0.3.0",
)

# Geliştirme ve üretim origin'leri `.env` üzerinden yönetilir; "*" kullanılmaz.
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_ayarlar().cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Base.metadata.create_all(engine)


@app.get("/", response_model=SaglikCikti, tags=["sistem"])
def kok_rota() -> SaglikCikti:
    """API servisinin ayakta olduğunu doğrulayan sağlık uç noktası."""
    return SaglikCikti(
        durum="hazir",
        uygulama="IST4017 Kişisel Bütçe Takibi API",
        surum="0.3.0",
        mesaj="Kişisel Bütçe Takibi API çalışıyor",
    )


app.include_router(auth.router)
app.include_router(profil.router)
app.include_router(hesaplar.router)
app.include_router(yonetim.router)
