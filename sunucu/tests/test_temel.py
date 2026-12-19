"""Aşama 1 temel altyapı, şema kısıtları, cascade ve tohum verisi testleri."""

from datetime import datetime, timezone

import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError

from app.guvenlik import sifre_dogrula, sifre_ozetle, token_dogrula, token_uret
from app.main import app
from app.orm_modeller import (
    ButceDB,
    HesapDB,
    IslemDB,
    KategoriDB,
    KrediEkstresiDB,
    KullaniciDB,
    TekrarlayanIslemDB,
)
from app.tohum import tohum_yukle


def _simdi() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ornek_kullanici_ekle(db, kullanici_adi: str = "deneme") -> KullaniciDB:
    kullanici = KullaniciDB(
        kullanici_adi=kullanici_adi,
        ad="Deneme",
        soyad="Kullanici",
        sifre_ozeti=sifre_ozetle("parola123"),
        rol="kullanici",
        olusturma_zamani=_simdi(),
        guncelleme_zamani=_simdi(),
    )
    db.add(kullanici)
    db.flush()
    return kullanici


def test_kok_saglik_uc_noktasi(client):
    cevap = client.get("/")
    assert cevap.status_code == 200
    govde = cevap.json()
    assert govde["durum"] == "hazir"
    assert govde["surum"] == app.version


def test_tum_tablolar_ve_foreign_keys_etkin(db_oturumu):
    tablo_adlari = set(inspect(db_oturumu.bind).get_table_names())
    assert tablo_adlari == {
        "kullanicilar",
        "hesaplar",
        "kategoriler",
        "islemler",
        "butceler",
        "kredi_ekstreleri",
        "tekrarlayan_islemler",
        "tekrarlayan_donem_kayitlari",
    }
    fk_durumu = db_oturumu.execute(text("PRAGMA foreign_keys")).scalar_one()
    assert fk_durumu == 1


def test_butce_bilesik_unique_constraint(db_oturumu):
    kullanici = _ornek_kullanici_ekle(db_oturumu, "butce_kullanici")
    kategori = KategoriDB(
        kullanici_id=None,
        ad="Market",
        tur="gider",
        olusturma_zamani=_simdi(),
    )
    db_oturumu.add(kategori)
    db_oturumu.flush()

    db_oturumu.add(
        ButceDB(
            kullanici_id=kullanici.id,
            kategori_id=kategori.id,
            ay="2026-12",
            sinir_kurus=100_000,
            olusturma_zamani=_simdi(),
        )
    )
    db_oturumu.commit()

    db_oturumu.add(
        ButceDB(
            kullanici_id=kullanici.id,
            kategori_id=kategori.id,
            ay="2026-12",
            sinir_kurus=150_000,
            olusturma_zamani=_simdi(),
        )
    )
    with pytest.raises(IntegrityError):
        db_oturumu.commit()
    db_oturumu.rollback()


def test_kredi_ekstresi_donem_unique_constraint(db_oturumu):
    kullanici = _ornek_kullanici_ekle(db_oturumu, "kredi_kullanici")
    hesap = HesapDB(
        kullanici_id=kullanici.id,
        ad="Kartim",
        tur="kredi",
        acilis_kurus=0,
        kredi_limiti_kurus=1_000_000,
        olusturma_zamani=_simdi(),
    )
    db_oturumu.add(hesap)
    db_oturumu.flush()

    db_oturumu.add(
        KrediEkstresiDB(
            kullanici_id=kullanici.id,
            kredi_hesap_id=hesap.id,
            donem="2026-12",
            ekstre_borcu_kurus=200_000,
            asgari_odeme_kurus=40_000,
            son_odeme_tarihi="2026-12-20",
            aylik_faiz_orani_bp=350,
            olusturma_zamani=_simdi(),
        )
    )
    db_oturumu.commit()

    db_oturumu.add(
        KrediEkstresiDB(
            kullanici_id=kullanici.id,
            kredi_hesap_id=hesap.id,
            donem="2026-12",
            ekstre_borcu_kurus=210_000,
            asgari_odeme_kurus=42_000,
            son_odeme_tarihi="2026-12-20",
            aylik_faiz_orani_bp=350,
            olusturma_zamani=_simdi(),
        )
    )
    with pytest.raises(IntegrityError):
        db_oturumu.commit()
    db_oturumu.rollback()


def test_tekrarlayan_islem_kismi_unique_indeks(db_oturumu):
    kullanici = _ornek_kullanici_ekle(db_oturumu, "tekrar_kullanici")
    hesap = HesapDB(
        kullanici_id=kullanici.id,
        ad="Banka",
        tur="banka",
        acilis_kurus=500_000,
        olusturma_zamani=_simdi(),
    )
    kategori = KategoriDB(
        kullanici_id=None,
        ad="Kira",
        tur="gider",
        olusturma_zamani=_simdi(),
    )
    db_oturumu.add_all([hesap, kategori])
    db_oturumu.flush()

    sablon = TekrarlayanIslemDB(
        kullanici_id=kullanici.id,
        hesap_id=hesap.id,
        kategori_id=kategori.id,
        tutar_kurus=300_000,
        aciklama="Ev kirasi",
        siklik="aylik",
        baslangic_tarihi="2026-12-01",
        sonraki_tarih="2026-12-01",
        olusturma_zamani=_simdi(),
    )
    db_oturumu.add(sablon)
    db_oturumu.flush()

    # Manuel işlemlerde tekrarlayan_islem_id NULL olduğu için birden çok kayıt serbesttir.
    db_oturumu.add_all(
        [
            IslemDB(
                kullanici_id=kullanici.id,
                hesap_id=hesap.id,
                kategori_id=kategori.id,
                tur="gider",
                kaynak="elle",
                tutar_kurus=10_000,
                tarih="2026-12-01",
                aciklama="Elle 1",
                olusturma_zamani=_simdi(),
            ),
            IslemDB(
                kullanici_id=kullanici.id,
                hesap_id=hesap.id,
                kategori_id=kategori.id,
                tur="gider",
                kaynak="elle",
                tutar_kurus=12_000,
                tarih="2026-12-01",
                aciklama="Elle 2",
                olusturma_zamani=_simdi(),
            ),
        ]
    )
    db_oturumu.commit()

    # Aynı tekrarlayan şablon ve dönem ikinci kez eklenemez.
    db_oturumu.add(
        IslemDB(
            kullanici_id=kullanici.id,
            hesap_id=hesap.id,
            kategori_id=kategori.id,
            tur="gider",
            kaynak="tekrarlayan",
            tutar_kurus=300_000,
            tarih="2026-12-01",
            aciklama="Kira",
            tekrarlayan_islem_id=sablon.id,
            tekrar_donemi="2026-12",
            olusturma_zamani=_simdi(),
        )
    )
    db_oturumu.commit()

    db_oturumu.add(
        IslemDB(
            kullanici_id=kullanici.id,
            hesap_id=hesap.id,
            kategori_id=kategori.id,
            tur="gider",
            kaynak="tekrarlayan",
            tutar_kurus=300_000,
            tarih="2026-12-01",
            aciklama="Kira ikinci",
            tekrarlayan_islem_id=sablon.id,
            tekrar_donemi="2026-12",
            olusturma_zamani=_simdi(),
        )
    )
    with pytest.raises(IntegrityError):
        db_oturumu.commit()
    db_oturumu.rollback()


def test_kullanici_silinince_bagli_veriler_cascade_silinir(db_oturumu):
    kullanici = _ornek_kullanici_ekle(db_oturumu, "silinecek")
    hesap = HesapDB(
        kullanici_id=kullanici.id,
        ad="Cuzdan",
        tur="nakit",
        acilis_kurus=50_000,
        olusturma_zamani=_simdi(),
    )
    kategori = KategoriDB(
        kullanici_id=kullanici.id,
        ad="Ozel Gider",
        tur="gider",
        olusturma_zamani=_simdi(),
    )
    db_oturumu.add_all([hesap, kategori])
    db_oturumu.flush()

    db_oturumu.add(
        IslemDB(
            kullanici_id=kullanici.id,
            hesap_id=hesap.id,
            kategori_id=kategori.id,
            tur="gider",
            kaynak="elle",
            tutar_kurus=5_000,
            tarih="2026-12-05",
            aciklama="Kahve",
            olusturma_zamani=_simdi(),
        )
    )
    db_oturumu.add(
        ButceDB(
            kullanici_id=kullanici.id,
            kategori_id=kategori.id,
            ay="2026-12",
            sinir_kurus=20_000,
            olusturma_zamani=_simdi(),
        )
    )
    db_oturumu.commit()

    db_oturumu.delete(kullanici)
    db_oturumu.commit()

    assert db_oturumu.execute(select(HesapDB)).scalars().all() == []
    assert db_oturumu.execute(select(KategoriDB)).scalars().all() == []
    assert db_oturumu.execute(select(IslemDB)).scalars().all() == []
    assert db_oturumu.execute(select(ButceDB)).scalars().all() == []


def test_sifre_ozetleme_ve_jwt_token_uretimi(db_oturumu):
    kullanici = _ornek_kullanici_ekle(db_oturumu, "guvenlik_test")
    assert kullanici.sifre_ozeti != "parola123"
    assert sifre_dogrula("parola123", kullanici.sifre_ozeti) is True
    assert sifre_dogrula("yanlis", kullanici.sifre_ozeti) is False

    token = token_uret(kullanici)
    cozulen = token_dogrula(token)
    assert cozulen["sub"] == str(kullanici.id)
    assert cozulen["rol"] == "kullanici"


def test_tohum_yukle_ve_idempotency(db_oturumu):
    ilk = tohum_yukle(db_oturumu)
    assert ilk["kullanici"] == 3
    assert ilk["kategori"] >= 10
    assert ilk["hesap"] == 4
    assert ilk["islem"] == 4
    assert ilk["butce"] == 1
    assert ilk["tekrarlayan"] == 1

    ikinci = tohum_yukle(db_oturumu)
    assert ikinci == {
        "kullanici": 0,
        "kategori": 0,
        "hesap": 0,
        "islem": 0,
        "butce": 0,
        "tekrarlayan": 0,
    }
