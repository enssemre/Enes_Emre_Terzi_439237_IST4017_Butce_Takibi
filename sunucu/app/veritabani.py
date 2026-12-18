"""SQLAlchemy 2 veritabanı bağlantısı, SQLite kilit/yabancı anahtar ayarları ve oturum bağımlılığı."""

from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.ayarlar import get_ayarlar


def sqlite_baglanti_ayarla(engine_nesnesi: Engine) -> None:
    """SQLite üzerinde yabancı anahtarları (CASCADE dahil) ve BEGIN IMMEDIATE kilidini açar.

    Varsayılan BEGIN DEFERRED yaklaşımı iki eşzamanlı yazma transaction'ını yazma anına
    kadar bekletip çakıştırabilir; BEGIN IMMEDIATE yazma niyetini transaction başında
    kilitleyerek finansal hareketlerde yarış durumlarını önler.
    """

    @event.listens_for(engine_nesnesi, "connect")
    def _baglanti_yapilandir(dbapi_baglanti, _kayit):
        dbapi_baglanti.isolation_level = None
        imlec = dbapi_baglanti.cursor()
        try:
            imlec.execute("PRAGMA foreign_keys=ON")
            imlec.execute("PRAGMA busy_timeout=5000")
        finally:
            imlec.close()

    @event.listens_for(engine_nesnesi, "begin")
    def _begin_immediate_gonder(baglanti):
        baglanti.exec_driver_sql("BEGIN IMMEDIATE")


def engine_olustur(veritabani_url: str | None = None) -> Engine:
    """Verilen URL ile SQLAlchemy engine nesnesini kurar ve SQLite ise yapılandırır."""
    hedef_url = veritabani_url or get_ayarlar().veritabani_url
    olusan_engine = create_engine(hedef_url, echo=False)
    if hedef_url.startswith("sqlite"):
        sqlite_baglanti_ayarla(olusan_engine)
    return olusan_engine


engine = engine_olustur()


class Base(DeclarativeBase):
    """Tüm SQLAlchemy ORM modellerinin miras aldığı bildirimsel taban sınıf."""


SessionLocal = sessionmaker(bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Her istek için ayrı bir veritabanı oturumu açar ve istek bitiminde kapatır."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
