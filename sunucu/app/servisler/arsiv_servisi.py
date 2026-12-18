"""30 günlük arşivleme zamanı ve süresi dolan arşivlerin kalıcı temizliği.

- Finans hesapları ve kişisel kategoriler silindiğinde 30 gün arşivlenir.
- Süre dolduğunda kişisel kategoriye bağlı bütçeler ve tekrarlayan işlem
  şablonları silinir; tamamlanmış işlemler ise silinmez, kategori bağlantısı
  koparılır (`kategori_id = None`) ve anlık kategori adı korunur.
- Yönetici tarafından yönetilen varsayılan kategoriler (`kullanici_id IS NULL`)
  asla otomatik kalıcı silme akışına girmez.
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.orm_modeller import HesapDB, IslemDB, KategoriDB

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
    """30 günlük arşiv süresi dolmuş hesapları ve kişisel kategorileri kalıcı siler."""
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
    silinecek_hesap_idleri = {h.id for h in silinecek_hesaplar}
    for hesap in silinecek_hesaplar:
        # Nakit/banka ödeme hesabı kalıcı silinirken, hâlâ aktif/yaşayan bir kredi
        # kartına yaptığı kredi ödemeleri silinmez; borç indirimi ve ekstre
        # tutarlılığı korunur (`hesap_id = None`, `hesap_adi_anlik` korunur).
        hesap_islemleri = (
            db.execute(select(IslemDB).where(IslemDB.hesap_id == hesap.id))
            .scalars()
            .all()
        )
        for islem in hesap_islemleri:
            kredi_odemesi_korunmali = (
                islem.tur == "kredi_odemesi"
                and islem.karsi_hesap_id is not None
                and islem.karsi_hesap_id not in silinecek_hesap_idleri
            )
            if kredi_odemesi_korunmali:
                islem.hesap_adi_anlik = hesap.ad
                islem.hesap_id = None
            else:
                db.delete(islem)

        if hesap.tur == "kredi":
            yetim_odemeler = (
                db.execute(
                    select(IslemDB).where(
                        IslemDB.karsi_hesap_id == hesap.id,
                        IslemDB.hesap_id.is_(None),
                    )
                )
                .scalars()
                .all()
            )
            for yetim in yetim_odemeler:
                db.delete(yetim)

        db.flush()
        db.delete(hesap)

    # Yalnızca kişisel kategoriler (kullanici_id IS NOT NULL) otomatik temizlenir;
    # varsayılan kategoriler (kullanici_id IS NULL) asla otomatik silinmez.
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
        # Tamamlanmış işlemler silinmez; kategori adı anlık görüntüsü güncellenir
        # ve kategori bağlantısı koparılır.
        bagli_islemler = (
            db.execute(
                select(IslemDB).where(IslemDB.kategori_id == kategori.id)
            )
            .scalars()
            .all()
        )
        for islem in bagli_islemler:
            islem.kategori_adi_anlik = kategori.ad
            islem.kategori_id = None
        db.flush()
        db.delete(kategori)

    if silinecek_hesaplar or silinecek_kategoriler:
        db.commit()

    return {
        "hesap": len(silinecek_hesaplar),
        "kategori": len(silinecek_kategoriler),
    }
