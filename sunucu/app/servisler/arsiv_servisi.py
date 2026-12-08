"""30 günlük arşivleme zamanı ve süresi dolan arşivlerin kalıcı temizliği.

Kullanıcı bir finans hesabını veya kişisel kategoriyi sildiğinde kayıt hemen
yok edilmez; 30 gün arşivde tutulur (geri yüklenebilir, yeni işlemlere kapalıdır,
geçmiş görünür). Süre dolduğunda bağlı işlem ve bütçe kayıtlarıyla birlikte
kalıcı olarak silinir. Bu mekanizma E1 kapsamındaki kullanıcı profili silmeden
ayrıdır.
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.orm_modeller import HesapDB, KategoriDB

ARSIV_GUN_SURESI = 30


def arsiv_zamanlari_hesapla(simdi: datetime | None = None) -> tuple[str, str]:
    """Arşivlenme anı ve 30 gün sonraki kalıcı silme zamanını ISO UTC döndürür."""
    an = simdi or datetime.now(timezone.utc)
    if an.tzinfo is None:
        an = an.replace(tzinfo=timezone.utc)
    kalici_silme = an + timedelta(days=ARSIV_GUN_SURESI)
    return an.isoformat(), kalici_silme.isoformat()


def suresi_dolan_arsivleri_temizle(
    db: Session,
    kullanici_id: int | None = None,
    simdi: datetime | None = None,
) -> dict[str, int]:
    """30 günlük arşiv süresi dolmuş hesap ve kişisel kategorileri kalıcı siler."""
    an = simdi or datetime.now(timezone.utc)
    if an.tzinfo is None:
        an = an.replace(tzinfo=timezone.utc)
    simdi_iso = an.isoformat()

    hesap_stmt = select(HesapDB).where(
        HesapDB.arsivlendi_mi.is_(True),
        HesapDB.kalici_silme_zamani.is_not(None),
        HesapDB.kalici_silme_zamani <= simdi_iso,
    )
    if kullanici_id is not None:
        hesap_stmt = hesap_stmt.where(HesapDB.kullanici_id == kullanici_id)

    silinecek_hesaplar = db.execute(hesap_stmt).scalars().all()
    for hesap in silinecek_hesaplar:
        db.delete(hesap)

    kategori_stmt = select(KategoriDB).where(
        KategoriDB.kullanici_id.is_not(None),
        KategoriDB.arsivlendi_mi.is_(True),
        KategoriDB.kalici_silme_zamani.is_not(None),
        KategoriDB.kalici_silme_zamani <= simdi_iso,
    )
    if kullanici_id is not None:
        kategori_stmt = kategori_stmt.where(KategoriDB.kullanici_id == kullanici_id)

    silinecek_kategoriler = db.execute(kategori_stmt).scalars().all()
    for kategori in silinecek_kategoriler:
        db.delete(kategori)

    if silinecek_hesaplar or silinecek_kategoriler:
        db.commit()

    return {
        "hesap": len(silinecek_hesaplar),
        "kategori": len(silinecek_kategoriler),
    }
