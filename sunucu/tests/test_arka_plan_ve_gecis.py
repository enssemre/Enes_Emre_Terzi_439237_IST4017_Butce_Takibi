"""Veri kaybı olmayan SQLite sadeleştirme şema geçişi testleri."""

from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker

from app.sema_gecisi import sqlite_semasini_guncelle
from app.servisler.hesap_servisi import HesapServisi
from app.servisler.rapor_servisi import RaporServisi


def _eski_sema_olustur(db_yolu: Path, *, arsivli_ekle: bool = False):
    engine = create_engine(f"sqlite:///{db_yolu}")
    with engine.begin() as b:
        b.execute(
            text(
                """
                CREATE TABLE kullanicilar (
                    id INTEGER PRIMARY KEY,
                    kullanici_adi VARCHAR(50) UNIQUE NOT NULL,
                    ad VARCHAR(80) NOT NULL,
                    soyad VARCHAR(80) NOT NULL,
                    sifre_ozeti VARCHAR(255) NOT NULL,
                    rol VARCHAR(20) NOT NULL,
                    olusturma_zamani VARCHAR(40) NOT NULL,
                    guncelleme_zamani VARCHAR(40) NOT NULL
                )
                """
            )
        )
        b.execute(
            text(
                """
                CREATE TABLE hesaplar (
                    id INTEGER PRIMARY KEY,
                    kullanici_id INTEGER NOT NULL REFERENCES kullanicilar(id) ON DELETE CASCADE,
                    ad VARCHAR(100) NOT NULL,
                    tur VARCHAR(20) NOT NULL,
                    acilis_kurus INTEGER NOT NULL,
                    kredi_limiti_kurus INTEGER,
                    arsivlendi_mi BOOLEAN NOT NULL,
                    arsivlenme_zamani VARCHAR(40),
                    kalici_silme_zamani VARCHAR(40),
                    olusturma_zamani VARCHAR(40) NOT NULL
                )
                """
            )
        )
        b.execute(
            text(
                """
                CREATE TABLE kategoriler (
                    id INTEGER PRIMARY KEY,
                    kullanici_id INTEGER REFERENCES kullanicilar(id) ON DELETE CASCADE,
                    ad VARCHAR(80) NOT NULL,
                    tur VARCHAR(20) NOT NULL,
                    arsivlendi_mi BOOLEAN NOT NULL,
                    arsivlenme_zamani VARCHAR(40),
                    kalici_silme_zamani VARCHAR(40),
                    olusturma_zamani VARCHAR(40) NOT NULL
                )
                """
            )
        )
        b.execute(
            text(
                """
                CREATE TABLE kredi_ekstreleri (
                    id INTEGER PRIMARY KEY,
                    kullanici_id INTEGER NOT NULL,
                    kredi_hesap_id INTEGER NOT NULL,
                    donem VARCHAR(7) NOT NULL,
                    ekstre_borcu_kurus INTEGER NOT NULL
                )
                """
            )
        )
        b.execute(
            text(
                """
                CREATE TABLE tekrarlayan_islemler (
                    id INTEGER PRIMARY KEY,
                    kullanici_id INTEGER NOT NULL REFERENCES kullanicilar(id) ON DELETE CASCADE,
                    hesap_id INTEGER REFERENCES hesaplar(id) ON DELETE SET NULL,
                    kategori_id INTEGER NOT NULL REFERENCES kategoriler(id) ON DELETE CASCADE,
                    tutar_kurus INTEGER NOT NULL,
                    aciklama VARCHAR(255) NOT NULL,
                    siklik VARCHAR(20) NOT NULL,
                    baslangic_tarihi VARCHAR(10) NOT NULL,
                    sonraki_tarih VARCHAR(10) NOT NULL,
                    aktif_mi BOOLEAN NOT NULL,
                    olusturma_zamani VARCHAR(40) NOT NULL
                )
                """
            )
        )
        b.execute(
            text(
                """
                CREATE TABLE islemler (
                    id INTEGER PRIMARY KEY,
                    kullanici_id INTEGER NOT NULL REFERENCES kullanicilar(id) ON DELETE CASCADE,
                    hesap_id INTEGER REFERENCES hesaplar(id) ON DELETE SET NULL,
                    hesap_adi_anlik VARCHAR(100),
                    karsi_hesap_id INTEGER REFERENCES hesaplar(id) ON DELETE SET NULL,
                    kategori_id INTEGER REFERENCES kategoriler(id) ON DELETE SET NULL,
                    kategori_adi_anlik VARCHAR(80),
                    tur VARCHAR(20) NOT NULL,
                    kaynak VARCHAR(20) NOT NULL,
                    tutar_kurus INTEGER NOT NULL,
                    tarih VARCHAR(10) NOT NULL,
                    aciklama VARCHAR(255) NOT NULL,
                    asgari_alti_uyari BOOLEAN NOT NULL,
                    eksi_bakiye_uyari BOOLEAN NOT NULL,
                    kredi_ekstre_id INTEGER,
                    tekrarlayan_islem_id INTEGER REFERENCES tekrarlayan_islemler(id) ON DELETE SET NULL,
                    tekrar_donemi VARCHAR(10),
                    olusturma_zamani VARCHAR(40) NOT NULL
                )
                """
            )
        )
        b.execute(
            text(
                """
                CREATE UNIQUE INDEX ux_islemler_kredi_faiz_ekstre
                ON islemler (kredi_ekstre_id)
                WHERE tur = 'kredi_faizi' AND kredi_ekstre_id IS NOT NULL
                """
            )
        )
        b.execute(
            text(
                """
                INSERT INTO kullanicilar VALUES
                (1, 'ayse', 'Ayse', 'Yilmaz', 'ozet', 'kullanici', '2026-01-01', '2026-01-01')
                """
            )
        )
        b.execute(
            text(
                """
                INSERT INTO hesaplar VALUES
                (1, 1, 'Banka', 'banka', 500000, NULL, 0, NULL, NULL, '2026-01-01'),
                (2, 1, 'Kart', 'kredi', 0, 1000000, 0, NULL, NULL, '2026-01-01')
                """
            )
        )
        b.execute(
            text(
                """
                INSERT INTO kategoriler VALUES
                (1, NULL, 'Market', 'gider', 0, NULL, NULL, '2026-01-01'),
                (2, NULL, 'Kredi Faizi', 'gider', 0, NULL, NULL, '2026-01-01')
                """
            )
        )
        b.execute(
            text(
                """
                INSERT INTO kredi_ekstreleri VALUES (1, 1, 2, '2026-12', 100000)
                """
            )
        )
        b.execute(
            text(
                """
                INSERT INTO islemler VALUES
                (1, 1, 2, 'Kart', NULL, 1, 'Market', 'gider', 'elle', 100000, '2026-12-10', 'Alisveris', 0, 0, NULL, NULL, NULL, '2026-12-10'),
                (2, 1, 1, 'Banka', 2, NULL, NULL, 'kredi_odemesi', 'kredi_odeme', 40000, '2026-12-20', 'Kart odemesi', 0, 0, 1, NULL, NULL, '2026-12-20'),
                (3, 1, 2, 'Kart', NULL, NULL, 'Kredi Faizi', 'kredi_faizi', 'kredi_faiz', 2700, '2027-01-01', 'Devir faizi', 0, 0, 1, NULL, NULL, '2027-01-01')
                """
            )
        )
        if arsivli_ekle:
            b.execute(
                text(
                    """
                    INSERT INTO hesaplar VALUES
                    (3, 1, 'Arsiv Banka', 'banka', 25000, NULL, 1, '2026-12-01', '2026-12-31', '2026-01-01')
                    """
                )
            )
            b.execute(
                text(
                    """
                    INSERT INTO kategoriler VALUES
                    (3, 1, 'Spor', 'gider', 0, NULL, NULL, '2026-01-01'),
                    (4, 1, 'Spor', 'gider', 1, '2026-12-01', '2026-12-31', '2026-01-02'),
                    (5, 1, 'Spor', 'gider', 1, '2026-12-02', '2027-01-01', '2026-01-03')
                    """
                )
            )
    return engine


def test_gecis_faiz_ve_kredi_odemesi_bakiye_toplamlarini_korur(tmp_path):
    db_yolu = tmp_path / "eski_faiz.db"
    engine = _eski_sema_olustur(db_yolu, arsivli_ekle=False)
    try:
        sonuc = sqlite_semasini_guncelle(engine)
        assert sonuc["gecis_uygulandi"] is True
        assert sonuc["yedek_yolu"] is not None
        assert Path(sonuc["yedek_yolu"]).exists()
        assert sonuc["donusturulen_faiz"] == 1
        assert sonuc["korunan_kredi_odemesi"] == 1

        # kredi_ekstreleri tablosu veri kaybını önlemek için DROP edilmez.
        assert "kredi_ekstreleri" in set(inspect(engine).get_table_names())

        # Faiz kaydı gider'e dönüşüp Kredi Faizi kategorisine bağlanır.
        with engine.connect() as b:
            faiz_satiri = b.execute(
                text("SELECT tur, kaynak, kategori_id, tutar_kurus, tarih FROM islemler WHERE id = 3")
            ).one()
            assert faiz_satiri == ("gider", "elle", 2, 2700, "2027-01-01")
            fk = b.execute(text("PRAGMA foreign_key_check")).fetchall()
            assert fk == []

        Session = sessionmaker(bind=engine)
        with Session() as db:
            hesap_servis = HesapServisi(db, 1)
            banka = hesap_servis.bakiye_hesapla_tekil(1) if hasattr(hesap_servis, "bakiye_hesapla_tekil") else None
            hesaplar = {h.id: h.guncel_bakiye_kurus for h in hesap_servis.listele()}
            assert banka is None
            # Banka: 500_000 - 40_000 = 460_000
            # Kart: 0 - 100_000 + 40_000 - 2_700 = -62_700
            assert hesaplar == {1: 460_000, 2: -62_700}

            rapor_servis = RaporServisi(db, 1)
            aralik = rapor_servis.aylik_kategori_toplamlari("2026-12")
            ocak = rapor_servis.aylik_kategori_toplamlari("2027-01")
            # kredi_odemesi (40_000) Aralık gider toplamına eklenmez!
            assert aralik.toplam_gider_kurus == 100_000
            # Dönüşen faiz Ocak gider toplamında yalnızca bir kez görünür!
            assert ocak.toplam_gider_kurus == 2_700
            assert ocak.kategoriler[0].kategori_adi == "Kredi Faizi"

        # Tekrar çalıştırma idempotenttir.
        ikinci = sqlite_semasini_guncelle(engine)
        assert ikinci["gecis_uygulandi"] is False
    finally:
        engine.dispose()


def test_gecis_arsivli_kayitlari_sessizce_aktiflemez_onayla_ad_cakismasi_cozulur(tmp_path):
    db_yolu = tmp_path / "eski_arsiv.db"
    engine = _eski_sema_olustur(db_yolu, arsivli_ekle=True)
    try:
        with pytest.raises(RuntimeError, match="Sessiz otomatik aktifleştirme engellendi"):
            sqlite_semasini_guncelle(engine, arsivli_kayitlari_aktifle=False)

        onayli = sqlite_semasini_guncelle(engine, arsivli_kayitlari_aktifle=True)
        assert onayli["gecis_uygulandi"] is True
        assert onayli["aktiflestirilen_hesap"] == 1
        assert onayli["aktiflestirilen_kategori"] == 2
        assert onayli["yeniden_adlandirilan_kategori"] == 2

        with engine.connect() as b:
            adlar = b.execute(
                text("SELECT id, ad FROM kategoriler WHERE kullanici_id = 1 ORDER BY id")
            ).fetchall()
            assert len(adlar) == 3
            assert adlar[0][1] == "Spor"
            assert adlar[1][1] == "Spor (Eski)"
            assert adlar[2][1] == "Spor (Eski #5)"
    finally:
        engine.dispose()
