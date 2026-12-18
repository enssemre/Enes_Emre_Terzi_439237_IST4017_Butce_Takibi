"""Süresi dolan arşivler için FastAPI yaşam döngüsü arka plan temizleyici."""

import asyncio
import logging
from datetime import datetime

from sqlalchemy.orm import Session, sessionmaker

from app.servisler.arsiv_servisi import suresi_dolan_arsivleri_temizle

logger = logging.getLogger("butce_arka_plan")


def arsiv_temizlik_turu_calistir(
    session_fabrikasi: sessionmaker,
    simdi: datetime | None = None,
) -> dict[str, int]:
    """Ayrı bir veritabanı oturumuyla süresi dolan kişisel arşivleri temizler.

    Hatalar yakalanıp kayda alınır; bir sonraki döngüde yeniden denenir.
    """
    db: Session | None = None
    try:
        db = session_fabrikasi()
        return suresi_dolan_arsivleri_temizle(db, kullanici_id=None, simdi=simdi)
    except Exception:
        if db is not None:
            db.rollback()
        logger.exception("Arsiv temizleme sirasinda hata olustu")
        return {"hesap": 0, "kategori": 0}
    finally:
        if db is not None:
            db.close()


async def arsiv_temizlik_dongusu(
    session_fabrikasi: sessionmaker,
    aralik_saniye: float,
) -> None:
    """Uygulama çalışırken periyodik olarak süresi dolan arşivleri temizler."""
    while True:
        await asyncio.sleep(aralik_saniye)
        await asyncio.to_thread(arsiv_temizlik_turu_calistir, session_fabrikasi)
