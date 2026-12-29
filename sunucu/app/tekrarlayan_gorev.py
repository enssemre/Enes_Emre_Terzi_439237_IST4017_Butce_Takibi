"""Otomatik tekrarlayan işlemler için hafif arka plan kontrol görevi (E5)."""

import asyncio
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.orm_modeller import TekrarlayanIslemDB
from app.servisler.tekrarlayan_servisi import (
    AZAMI_OTOMATIK_DONEM_TEK_TUR,
    _bugun_iso,
    tek_sablon_otomatik_isle,
)

logger = logging.getLogger("butce.tekrarlayan")


def tum_otomatik_tekrarlayanlari_isle(
    session_fabrikasi: sessionmaker[Session],
    *,
    referans_tarih: str | None = None,
    azami_donem: int = AZAMI_OTOMATIK_DONEM_TEK_TUR,
) -> dict[str, int]:
    """Vadesi gelmiş tüm aktif otomatik şablonları şablon bazlı izolasyonla işler.

    Bir şablonda oluşan hata yalnızca o şablonun oturumunu geri alır ve diğer
    şablonların işlenmesini engellemez; günlükte kişisel veya hassas veri
    yer almaz.
    """
    bugun_tarih = _bugun_iso(referans_tarih)
    with session_fabrikasi() as liste_db:
        aday_id_listesi = (
            liste_db.execute(
                select(TekrarlayanIslemDB.id)
                .where(
                    TekrarlayanIslemDB.aktif_mi.is_(True),
                    TekrarlayanIslemDB.otomatik_olustur.is_(True),
                    TekrarlayanIslemDB.sonraki_tarih <= bugun_tarih,
                )
                .order_by(
                    TekrarlayanIslemDB.sonraki_tarih.asc(),
                    TekrarlayanIslemDB.id.asc(),
                )
            )
            .scalars()
            .all()
        )

    islenen_sablon = 0
    olusturulan_islem = 0
    hatali_sablon = 0

    for sablon_id in aday_id_listesi:
        with session_fabrikasi() as islem_db:
            try:
                eklenen = tek_sablon_otomatik_isle(
                    islem_db,
                    sablon_id,
                    referans_tarih=bugun_tarih,
                    azami_donem=azami_donem,
                )
                islenen_sablon += 1
                olusturulan_islem += eklenen
            except Exception as exc:
                islem_db.rollback()
                hatali_sablon += 1
                logger.warning(
                    "Otomatik tekrarlayan şablon işlenemedi: sablon_id=%s hata_turu=%s",
                    sablon_id,
                    type(exc).__name__,
                )

    return {
        "islenen_sablon": islenen_sablon,
        "olusturulan_islem": olusturulan_islem,
        "hatali_sablon": hatali_sablon,
    }


async def tekrarlayan_kontrol_dongusu(
    session_fabrikasi: sessionmaker[Session],
    aralik_saniye: float,
) -> None:
    """Uygulama çalıştığı sürece periyodik olarak otomatik şablonları denetler."""
    etkin_aralik = max(float(aralik_saniye), 0.01)
    while True:
        try:
            await asyncio.sleep(etkin_aralik)
            await asyncio.to_thread(
                tum_otomatik_tekrarlayanlari_isle,
                session_fabrikasi,
            )
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning(
                "Otomatik tekrarlayan kontrol döngüsü hatası: hata_turu=%s",
                type(exc).__name__,
            )
