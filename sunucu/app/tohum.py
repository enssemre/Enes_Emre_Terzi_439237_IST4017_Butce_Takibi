"""Tek komutluk (`python -m app.tohum`) başlangıç verisi yükleyicisi.

PDF O9 gereği her rolden en az bir hesap (`yonetici` ve `kullanici`), varsayılan
kategoriler (ayrı `"Kredi Faizi"` gider kalemi dahil) ve örnek finans verileri
idempotent biçimde yüklenir.
"""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.guvenlik import sifre_ozetle
from app.orm_modeller import (
    ButceDB,
    HesapDB,
    IslemDB,
    KategoriDB,
    KullaniciDB,
    TekrarlayanIslemDB,
)
from app.sema_gecisi import sqlite_semasini_guncelle
from app.veritabani import Base, SessionLocal, engine

VARSAYILAN_KATEGORILER: list[tuple[str, str]] = [
    ("Market", "gider"),
    ("Ulasim", "gider"),
    ("Kira", "gider"),
    ("Faturalar", "gider"),
    ("Saglik", "gider"),
    ("Eglence", "gider"),
    ("Kredi Faizi", "gider"),
    ("Maas", "gelir"),
    ("Burs", "gelir"),
    ("Ek Gelir", "gelir"),
]


def _simdi_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _kullanici_getir_veya_ekle(
    db: Session,
    *,
    kullanici_adi: str,
    ad: str,
    soyad: str,
    sifre: str,
    rol: str,
) -> tuple[KullaniciDB, bool]:
    mevcut = db.execute(
        select(KullaniciDB).where(KullaniciDB.kullanici_adi == kullanici_adi)
    ).scalar_one_or_none()
    if mevcut is not None:
        return mevcut, False

    simdi = _simdi_iso()
    yeni = KullaniciDB(
        kullanici_adi=kullanici_adi,
        ad=ad,
        soyad=soyad,
        sifre_ozeti=sifre_ozetle(sifre),
        rol=rol,
        olusturma_zamani=simdi,
        guncelleme_zamani=simdi,
    )
    db.add(yeni)
    db.flush()
    return yeni, True


def _varsayilan_kategori_getir_veya_ekle(
    db: Session, *, ad: str, tur: str
) -> tuple[KategoriDB, bool]:
    mevcut = db.execute(
        select(KategoriDB).where(
            KategoriDB.kullanici_id.is_(None),
            KategoriDB.ad == ad,
            KategoriDB.tur == tur,
        )
    ).scalar_one_or_none()
    if mevcut is not None:
        return mevcut, False

    yeni = KategoriDB(
        kullanici_id=None,
        ad=ad,
        tur=tur,
        olusturma_zamani=_simdi_iso(),
    )
    db.add(yeni)
    db.flush()
    return yeni, True


def _hesap_getir_veya_ekle(
    db: Session,
    *,
    kullanici_id: int,
    ad: str,
    tur: str,
    acilis_kurus: int,
    kredi_limiti_kurus: int | None = None,
) -> tuple[HesapDB, bool]:
    mevcut = db.execute(
        select(HesapDB).where(
            HesapDB.kullanici_id == kullanici_id,
            HesapDB.ad == ad,
            HesapDB.tur == tur,
        )
    ).scalar_one_or_none()
    if mevcut is not None:
        return mevcut, False

    yeni = HesapDB(
        kullanici_id=kullanici_id,
        ad=ad,
        tur=tur,
        acilis_kurus=acilis_kurus,
        kredi_limiti_kurus=kredi_limiti_kurus,
        olusturma_zamani=_simdi_iso(),
    )
    db.add(yeni)
    db.flush()
    return yeni, True


def tohum_yukle(db: Session) -> dict[str, int]:
    """Örnek kullanıcı, varsayılan kategori, hesap, işlem ve bütçe verisini yükler.

    Var olan kayıtları tekrar eklemez; yeniden çalıştırıldığında güvenlidir.
    """
    eklenen_kullanici = 0
    eklenen_kategori = 0
    eklenen_hesap = 0
    eklenen_islem = 0
    eklenen_butce = 0
    eklenen_tekrarlayan = 0

    for ad, tur in VARSAYILAN_KATEGORILER:
        _, eklendi = _varsayilan_kategori_getir_veya_ekle(db, ad=ad, tur=tur)
        if eklendi:
            eklenen_kategori += 1

    _, yonetici_eklendi = _kullanici_getir_veya_ekle(
        db,
        kullanici_adi="yonetici",
        ad="Sistem",
        soyad="Yoneticisi",
        sifre="yonetici123",
        rol="yonetici",
    )
    if yonetici_eklendi:
        eklenen_kullanici += 1

    ayse, ayse_eklendi = _kullanici_getir_veya_ekle(
        db,
        kullanici_adi="ayse",
        ad="Ayse",
        soyad="Yilmaz",
        sifre="ayse1234",
        rol="kullanici",
    )
    if ayse_eklendi:
        eklenen_kullanici += 1

    mehmet, mehmet_eklendi = _kullanici_getir_veya_ekle(
        db,
        kullanici_adi="mehmet",
        ad="Mehmet",
        soyad="Demir",
        sifre="mehmet12",
        rol="kullanici",
    )
    if mehmet_eklendi:
        eklenen_kullanici += 1

    ayse_nakit, nakit_eklendi = _hesap_getir_veya_ekle(
        db, kullanici_id=ayse.id, ad="Cuzdan", tur="nakit", acilis_kurus=150_000
    )
    ayse_banka, banka_eklendi = _hesap_getir_veya_ekle(
        db, kullanici_id=ayse.id, ad="Vadesiz Banka", tur="banka", acilis_kurus=1_250_000
    )
    ayse_kredi, kredi_eklendi = _hesap_getir_veya_ekle(
        db,
        kullanici_id=ayse.id,
        ad="Bonus Kart",
        tur="kredi",
        acilis_kurus=0,
        kredi_limiti_kurus=2_000_000,
    )
    mehmet_nakit, m_nakit_eklendi = _hesap_getir_veya_ekle(
        db, kullanici_id=mehmet.id, ad="Nakit", tur="nakit", acilis_kurus=80_000
    )
    eklenen_hesap += sum(
        [nakit_eklendi, banka_eklendi, kredi_eklendi, m_nakit_eklendi]
    )

    kategori_haritasi = {
        (k.ad, k.tur): k
        for k in db.execute(
            select(KategoriDB).where(KategoriDB.kullanici_id.is_(None))
        ).scalars()
    }

    bugun_ay = datetime.now(timezone.utc).strftime("%Y-%m")
    ornek_islemler = [
        (
            ayse.id,
            ayse_banka.id,
            kategori_haritasi[("Maas", "gelir")].id,
            "gelir",
            3_500_000,
            f"{bugun_ay}-01",
            "Aylik maas girisi",
        ),
        (
            ayse.id,
            ayse_nakit.id,
            kategori_haritasi[("Market", "gider")].id,
            "gider",
            85_000,
            f"{bugun_ay}-03",
            "Haftalik market alisverisi",
        ),
        (
            ayse.id,
            ayse_kredi.id,
            kategori_haritasi[("Faturalar", "gider")].id,
            "gider",
            120_000,
            f"{bugun_ay}-05",
            "Elektrik ve internet faturasi",
        ),
        (
            mehmet.id,
            mehmet_nakit.id,
            kategori_haritasi[("Ulasim", "gider")].id,
            "gider",
            25_000,
            f"{bugun_ay}-04",
            "Toplu tasima kart dolumu",
        ),
    ]

    for kullanici_id, hesap_id, kategori_id, tur, tutar, tarih, aciklama in ornek_islemler:
        mevcut_islem = db.execute(
            select(IslemDB).where(
                IslemDB.kullanici_id == kullanici_id,
                IslemDB.hesap_id == hesap_id,
                IslemDB.tarih == tarih,
                IslemDB.aciklama == aciklama,
            )
        ).scalar_one_or_none()
        if mevcut_islem is None:
            hesap = db.get(HesapDB, hesap_id)
            kategori = db.get(KategoriDB, kategori_id)
            db.add(
                IslemDB(
                    kullanici_id=kullanici_id,
                    hesap_id=hesap_id,
                    hesap_adi_anlik=hesap.ad if hesap else None,
                    kategori_id=kategori_id,
                    kategori_adi_anlik=kategori.ad if kategori else None,
                    tur=tur,
                    kaynak="elle",
                    tutar_kurus=tutar,
                    tarih=tarih,
                    aciklama=aciklama,
                    olusturma_zamani=_simdi_iso(),
                )
            )
            eklenen_islem += 1

    market_kat = kategori_haritasi[("Market", "gider")]
    mevcut_butce = db.execute(
        select(ButceDB).where(
            ButceDB.kullanici_id == ayse.id,
            ButceDB.kategori_id == market_kat.id,
            ButceDB.ay == bugun_ay,
        )
    ).scalar_one_or_none()
    if mevcut_butce is None:
        db.add(
            ButceDB(
                kullanici_id=ayse.id,
                kategori_id=market_kat.id,
                ay=bugun_ay,
                sinir_kurus=100_000,
                olusturma_zamani=_simdi_iso(),
            )
        )
        eklenen_butce += 1

    kira_kat = kategori_haritasi[("Kira", "gider")]
    mevcut_tekrarlayan = db.execute(
        select(TekrarlayanIslemDB).where(
            TekrarlayanIslemDB.kullanici_id == ayse.id,
            TekrarlayanIslemDB.kategori_id == kira_kat.id,
            TekrarlayanIslemDB.aciklama == "Aylik ev kirasi",
        )
    ).scalar_one_or_none()
    if mevcut_tekrarlayan is None:
        kira_tarihi = f"{bugun_ay}-05"
        db.add(
            TekrarlayanIslemDB(
                kullanici_id=ayse.id,
                hesap_id=ayse_banka.id,
                hesap_adi_anlik=ayse_banka.ad,
                kategori_id=kira_kat.id,
                tutar_kurus=1_200_000,
                aciklama="Aylik ev kirasi",
                siklik="aylik",
                baslangic_tarihi=kira_tarihi,
                sonraki_tarih=kira_tarihi,
                aktif_mi=True,
                olusturma_zamani=_simdi_iso(),
            )
        )
        eklenen_tekrarlayan += 1

    db.commit()
    return {
        "kullanici": eklenen_kullanici,
        "kategori": eklenen_kategori,
        "hesap": eklenen_hesap,
        "islem": eklenen_islem,
        "butce": eklenen_butce,
        "tekrarlayan": eklenen_tekrarlayan,
    }


def main() -> None:
    """Tabloları oluşturur, gerekirse SQLite geçişini uygular ve tohum verisini yükler."""
    Base.metadata.create_all(engine)
    sqlite_semasini_guncelle(engine)
    db = SessionLocal()
    try:
        sonuc = tohum_yukle(db)
        print(f"Tohum verisi yuklendi: {sonuc}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
