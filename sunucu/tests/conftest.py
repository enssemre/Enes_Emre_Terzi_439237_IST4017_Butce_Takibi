"""Ortak pytest fixture'ları — her test izole, bellek içi SQLite veritabanıyla başlar."""

import os
from datetime import datetime, timezone

# `app` modülleri içe aktarılmadan önce test ortam değişkenleri tanımlanır;
# böylece import sırasında diskte kalıcı `butce.db` oluşturulmaz.
os.environ.setdefault("SECRET_KEY", "test-gizli-anahtar-en-az-32-bayt-uzunlukta")
os.environ["VERITABANI_URL"] = "sqlite:///:memory:"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.guvenlik import sifre_ozetle, token_uret
from app.hiz_siniri import giris_hiz_sinirlayici
from app.main import app
from app.orm_modeller import HesapDB, KategoriDB, KullaniciDB
from app.veritabani import Base, engine, get_db, sqlite_baglanti_ayarla


@pytest.fixture(scope="session", autouse=True)
def _test_oturumunu_kapat():
    """Test oturumu sonunda uygulama motorunu kapatarak açık tutamaç bırakmaz."""
    yield
    engine.dispose()


@pytest.fixture
def test_db_session_fabrikasi():
    """Her test için temiz bir `:memory:` SQLite veritabanı kurar."""
    test_engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    sqlite_baglanti_ayarla(test_engine)
    Base.metadata.create_all(test_engine)
    session_fabrikasi = sessionmaker(bind=test_engine)
    yield session_fabrikasi
    Base.metadata.drop_all(test_engine)
    test_engine.dispose()


@pytest.fixture
def db_oturumu(test_db_session_fabrikasi):
    """Doğrudan ORM ve servis testleri için izole veritabanı oturumu verir."""
    db = test_db_session_fabrikasi()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def client(test_db_session_fabrikasi):
    """TestClient içinde `get_db` bağımlılığını bellek içi test veritabanına bağlar."""

    def _get_db_test():
        db = test_db_session_fabrikasi()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _get_db_test
    app.state.session_fabrikasi = test_db_session_fabrikasi
    app.state.tekrarlayan_kontrol_aralik_saniye = 60.0
    giris_hiz_sinirlayici.sifirla()
    try:
        with TestClient(app) as test_istemcisi:
            yield test_istemcisi
    finally:
        giris_hiz_sinirlayici.sifirla()
        app.dependency_overrides.clear()
        app.state.session_fabrikasi = None
        app.state.tekrarlayan_kontrol_aralik_saniye = None


@pytest.fixture
def tohum_kullanicilar(test_db_session_fabrikasi):
    """Test veritabanına bir yönetici, bir hesabı olan kullanıcı ve bir hesap ekler."""
    db = test_db_session_fabrikasi()
    try:
        simdi = datetime.now(timezone.utc).isoformat()
        yonetici = KullaniciDB(
            kullanici_adi="yonetici_test",
            ad="Sistem",
            soyad="Yoneticisi",
            sifre_ozeti=sifre_ozetle("yonetici123"),
            rol="yonetici",
            olusturma_zamani=simdi,
            guncelleme_zamani=simdi,
        )
        kullanici = KullaniciDB(
            kullanici_adi="ayse_test",
            ad="Ayse",
            soyad="Yilmaz",
            sifre_ozeti=sifre_ozetle("ayse1234"),
            rol="kullanici",
            olusturma_zamani=simdi,
            guncelleme_zamani=simdi,
        )
        ikinci_kullanici = KullaniciDB(
            kullanici_adi="mehmet_test",
            ad="Mehmet",
            soyad="Demir",
            sifre_ozeti=sifre_ozetle("mehmet12"),
            rol="kullanici",
            olusturma_zamani=simdi,
            guncelleme_zamani=simdi,
        )
        db.add_all([yonetici, kullanici, ikinci_kullanici])
        db.flush()

        db.add(
            HesapDB(
                kullanici_id=kullanici.id,
                ad="Cuzdan",
                tur="nakit",
                acilis_kurus=100_000,
                olusturma_zamani=simdi,
            )
        )
        db.add(
            KategoriDB(
                kullanici_id=None,
                ad="Market",
                tur="gider",
                olusturma_zamani=simdi,
            )
        )
        db.commit()
        db.refresh(yonetici)
        db.refresh(kullanici)
        db.refresh(ikinci_kullanici)
        return yonetici, kullanici, ikinci_kullanici
    finally:
        db.close()


@pytest.fixture
def yonetici_token(tohum_kullanicilar):
    yonetici, _, _ = tohum_kullanicilar
    return token_uret(yonetici)


@pytest.fixture
def kullanici_token(tohum_kullanicilar):
    _, kullanici, _ = tohum_kullanicilar
    return token_uret(kullanici)


@pytest.fixture
def ikinci_kullanici_token(tohum_kullanicilar):
    _, _, ikinci_kullanici = tohum_kullanicilar
    return token_uret(ikinci_kullanici)
