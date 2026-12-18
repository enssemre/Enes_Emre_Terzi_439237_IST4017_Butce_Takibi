"""SQLite şema geçişi ve FastAPI lifespan arka plan temizliği testleri."""

import time
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from app.arka_plan import arsiv_temizlik_turu_calistir
from app.main import app
from app.orm_modeller import HesapDB, IslemDB, KategoriDB, KullaniciDB
from app.sema_gecisi import sqlite_semasini_guncelle
from app.veritabani import Base, sqlite_baglanti_ayarla


def test_eski_sqlite_semasi_veri_kaybi_olmadan_gecirilir(tmp_path):
    db_yolu = tmp_path / "eski_asama3.db"
    eski_engine = create_engine(f"sqlite:///{db_yolu}")

    # Aşama 3 şeması: `kategori_adi_anlik` yok ve `kategori_id` ON DELETE CASCADE.
    with eski_engine.begin() as conn:
        conn.exec_driver_sql("PRAGMA foreign_keys = ON")
        conn.exec_driver_sql(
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
        conn.exec_driver_sql(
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
        conn.exec_driver_sql(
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
        conn.exec_driver_sql(
            """
            CREATE TABLE tekrarlayan_islemler (
                id INTEGER PRIMARY KEY,
                kullanici_id INTEGER NOT NULL REFERENCES kullanicilar(id) ON DELETE CASCADE,
                hesap_id INTEGER NOT NULL REFERENCES hesaplar(id) ON DELETE CASCADE,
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
        conn.exec_driver_sql(
            """
            CREATE TABLE islemler (
                id INTEGER PRIMARY KEY,
                kullanici_id INTEGER NOT NULL REFERENCES kullanicilar(id) ON DELETE CASCADE,
                hesap_id INTEGER NOT NULL REFERENCES hesaplar(id) ON DELETE CASCADE,
                karsi_hesap_id INTEGER REFERENCES hesaplar(id) ON DELETE SET NULL,
                kategori_id INTEGER REFERENCES kategoriler(id) ON DELETE CASCADE,
                tur VARCHAR(20) NOT NULL,
                kaynak VARCHAR(20) NOT NULL,
                tutar_kurus INTEGER NOT NULL CHECK (tutar_kurus > 0),
                tarih VARCHAR(10) NOT NULL,
                aciklama VARCHAR(255) NOT NULL,
                asgari_alti_uyari BOOLEAN NOT NULL,
                eksi_bakiye_uyari BOOLEAN NOT NULL,
                tekrarlayan_islem_id INTEGER REFERENCES tekrarlayan_islemler(id) ON DELETE SET NULL,
                tekrar_donemi VARCHAR(10),
                olusturma_zamani VARCHAR(40) NOT NULL
            )
            """
        )
        conn.exec_driver_sql(
            "INSERT INTO kullanicilar VALUES (1, 'ayse', 'Ayse', 'Yilmaz', 'x', 'kullanici', '2026-12-01', '2026-12-01')"
        )
        conn.exec_driver_sql(
            "INSERT INTO hesaplar VALUES (1, 1, 'Cuzdan', 'nakit', 10000, NULL, 0, NULL, NULL, '2026-12-01')"
        )
        conn.exec_driver_sql(
            "INSERT INTO kategoriler VALUES (1, 1, 'Kitap', 'gider', 0, NULL, NULL, '2026-12-01')"
        )
        conn.exec_driver_sql(
            "INSERT INTO islemler VALUES (1, 1, 1, NULL, 1, 'gider', 'elle', 4500, '2026-12-02', 'Roman', 0, 0, NULL, NULL, '2026-12-02')"
        )

    sqlite_baglanti_ayarla(eski_engine)
    sonuc = sqlite_semasini_guncelle(eski_engine)
    assert sonuc["gecis_uygulandi"] is True
    assert sonuc["guncellenen_islem"] == 1

    # İkinci çalıştırma idempotent olmalıdır.
    ikinci = sqlite_semasini_guncelle(eski_engine)
    assert ikinci["gecis_uygulandi"] is False

    # Eski satırın anlık kategori adı dolmuş, foreign_keys=ON geri yüklenmiş ve
    # kategori silinince işlem silinmeyip kategori_id NULL olmalıdır.
    with eski_engine.begin() as conn:
        fk_durumu = conn.execute(text("PRAGMA foreign_keys")).scalar_one()
        assert fk_durumu == 1
        satir = conn.execute(
            text("SELECT tutar_kurus, kategori_adi_anlik FROM islemler WHERE id = 1")
        ).one()
        assert satir[0] == 4500
        assert satir[1] == "Kitap"

        conn.execute(text("DELETE FROM kategoriler WHERE id = 1"))
        kalan = conn.execute(
            text("SELECT kategori_id, kategori_adi_anlik, tutar_kurus FROM islemler WHERE id = 1")
        ).one()
        assert kalan[0] is None
        assert kalan[1] == "Kitap"
        assert kalan[2] == 4500

    eski_engine.dispose()


def test_lifespan_baslangic_periyodik_temizlik_hata_toparlama_ve_temiz_kapanis(
    tmp_path,
):
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'lifespan_temizlik.db'}",
        poolclass=NullPool,
    )
    sqlite_baglanti_ayarla(test_engine)
    Base.metadata.create_all(test_engine)
    session_fabrikasi = sessionmaker(bind=test_engine)

    gecmis_silme = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    arsiv_ani = (datetime.now(timezone.utc) - timedelta(days=31)).isoformat()
    simdi_str = datetime.now(timezone.utc).isoformat()

    db = session_fabrikasi()
    try:
        u = KullaniciDB(
            kullanici_adi="arka_plan_u",
            ad="Arka",
            soyad="Plan",
            sifre_ozeti="x",
            rol="kullanici",
            olusturma_zamani=simdi_str,
            guncelleme_zamani=simdi_str,
        )
        db.add(u)
        db.flush()

        suresi_dolmus_hesap = HesapDB(
            kullanici_id=u.id,
            ad="Eski Hesap",
            tur="nakit",
            acilis_kurus=10_000,
            arsivlendi_mi=True,
            arsivlenme_zamani=arsiv_ani,
            kalici_silme_zamani=gecmis_silme,
            olusturma_zamani=arsiv_ani,
        )
        aktif_hesap = HesapDB(
            kullanici_id=u.id,
            ad="Aktif Hesap",
            tur="nakit",
            acilis_kurus=50_000,
            olusturma_zamani=simdi_str,
        )
        suresi_dolmus_kat = KategoriDB(
            kullanici_id=u.id,
            ad="Gecici",
            tur="gider",
            arsivlendi_mi=True,
            arsivlenme_zamani=arsiv_ani,
            kalici_silme_zamani=gecmis_silme,
            olusturma_zamani=arsiv_ani,
        )
        arsivli_varsayilan = KategoriDB(
            kullanici_id=None,
            ad="Eski Varsayilan",
            tur="gider",
            arsivlendi_mi=True,
            arsivlenme_zamani=arsiv_ani,
            kalici_silme_zamani=None,
            olusturma_zamani=arsiv_ani,
        )
        db.add_all(
            [suresi_dolmus_hesap, aktif_hesap, suresi_dolmus_kat, arsivli_varsayilan]
        )
        db.flush()

        db.add(
            IslemDB(
                kullanici_id=u.id,
                hesap_id=aktif_hesap.id,
                kategori_id=suresi_dolmus_kat.id,
                kategori_adi_anlik="Gecici",
                tur="gider",
                kaynak="elle",
                tutar_kurus=12_000,
                tarih="2026-12-01",
                aciklama="Korunan islem",
                olusturma_zamani=simdi_str,
            )
        )
        db.commit()
        silinen_hesap_id = suresi_dolmus_hesap.id
        silinen_kat_id = suresi_dolmus_kat.id
        varsayilan_id = arsivli_varsayilan.id
        aktif_hesap_id = aktif_hesap.id
        kullanici_id = u.id
    finally:
        db.close()

    # Hatalı oturum fabrikası bile istisna fırlatmadan loglayıp döner.
    def bozuk_fabrika():
        raise RuntimeError("Gecici DB hatasi")

    hata_sonucu = arsiv_temizlik_turu_calistir(bozuk_fabrika)
    assert hata_sonucu == {"hesap": 0, "kategori": 0}

    app.state.session_fabrikasi = session_fabrikasi
    app.state.arsiv_temizlik_aralik_saniye = 0.05
    try:
        with TestClient(app) as test_client:
            assert test_client.get("/").status_code == 200
            gorev = app.state.arsiv_temizlik_gorevi

            # Başlangıç temizliği süresi dolanları hemen temizlemiş olmalı.
            db_kontrol = session_fabrikasi()
            try:
                assert db_kontrol.get(HesapDB, silinen_hesap_id) is None
                assert db_kontrol.get(KategoriDB, silinen_kat_id) is None
                assert db_kontrol.get(KategoriDB, varsayilan_id) is not None

                # Çalışırken yeni süresi dolan bir kişisel kategori ekle -> periyodik tur temizlemeli.
                yeni_dolan = KategoriDB(
                    kullanici_id=kullanici_id,
                    ad="Periyodik Silinen",
                    tur="gider",
                    arsivlendi_mi=True,
                    arsivlenme_zamani=arsiv_ani,
                    kalici_silme_zamani=gecmis_silme,
                    olusturma_zamani=arsiv_ani,
                )
                db_kontrol.add(yeni_dolan)
                db_kontrol.flush()
                yeni_dolan_id = yeni_dolan.id
                db_kontrol.add(
                    IslemDB(
                        kullanici_id=kullanici_id,
                        hesap_id=aktif_hesap_id,
                        kategori_id=yeni_dolan_id,
                        kategori_adi_anlik="Periyodik Silinen",
                        tur="gider",
                        kaynak="elle",
                        tutar_kurus=3_000,
                        tarih="2026-12-02",
                        aciklama="Korunmali",
                        olusturma_zamani=simdi_str,
                    )
                )
                db_kontrol.commit()
            finally:
                db_kontrol.close()

            # Periyodik görevin çalışması için kısa bekleme (en çok 2 sn).
            temizlendi = False
            for _ in range(40):
                time.sleep(0.05)
                db_son = session_fabrikasi()
                try:
                    if db_son.get(KategoriDB, yeni_dolan_id) is None:
                        temizlendi = True
                        break
                finally:
                    db_son.close()
            assert temizlendi is True

        # Context çıkışı sonrası arka plan görevi düzgün durmuş olmalıdır.
        assert gorev.done()
    finally:
        app.state.session_fabrikasi = None
        app.state.arsiv_temizlik_aralik_saniye = None
        Base.metadata.drop_all(test_engine)
        test_engine.dispose()


def test_asama4_sqlite_semasi_kredi_ekstre_sutunu_ile_gecirilir(tmp_path):
    """Aşama 4 şemasında eksik olan `kredi_ekstre_id` ve kısmi indeks güvenle eklenir."""
    db_yolu = tmp_path / "asama4_gecis.db"
    asama4_engine = create_engine(f"sqlite:///{db_yolu}")

    with asama4_engine.begin() as conn:
        conn.exec_driver_sql("PRAGMA foreign_keys = ON")
        conn.exec_driver_sql(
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
        conn.exec_driver_sql(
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
        conn.exec_driver_sql(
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
        conn.exec_driver_sql(
            """
            CREATE TABLE tekrarlayan_islemler (
                id INTEGER PRIMARY KEY,
                kullanici_id INTEGER NOT NULL REFERENCES kullanicilar(id) ON DELETE CASCADE,
                hesap_id INTEGER NOT NULL REFERENCES hesaplar(id) ON DELETE CASCADE,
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
        conn.exec_driver_sql(
            """
            CREATE TABLE kredi_ekstreleri (
                id INTEGER PRIMARY KEY,
                kullanici_id INTEGER NOT NULL REFERENCES kullanicilar(id) ON DELETE CASCADE,
                kredi_hesap_id INTEGER NOT NULL REFERENCES hesaplar(id) ON DELETE CASCADE,
                donem VARCHAR(7) NOT NULL,
                ekstre_borcu_kurus INTEGER NOT NULL,
                asgari_odeme_kurus INTEGER NOT NULL,
                son_odeme_tarihi VARCHAR(10) NOT NULL,
                aylik_faiz_orani_bp INTEGER NOT NULL,
                odenen_kurus INTEGER NOT NULL,
                devreden_borc_kurus INTEGER NOT NULL,
                uygulanan_faiz_kurus INTEGER NOT NULL,
                faiz_uygulandi_mi BOOLEAN NOT NULL,
                olusturma_zamani VARCHAR(40) NOT NULL
            )
            """
        )
        conn.exec_driver_sql(
            """
            CREATE TABLE islemler (
                id INTEGER PRIMARY KEY,
                kullanici_id INTEGER NOT NULL REFERENCES kullanicilar(id) ON DELETE CASCADE,
                hesap_id INTEGER NOT NULL REFERENCES hesaplar(id) ON DELETE CASCADE,
                karsi_hesap_id INTEGER REFERENCES hesaplar(id) ON DELETE SET NULL,
                kategori_id INTEGER REFERENCES kategoriler(id) ON DELETE SET NULL,
                kategori_adi_anlik VARCHAR(80),
                tur VARCHAR(20) NOT NULL,
                kaynak VARCHAR(20) NOT NULL,
                tutar_kurus INTEGER NOT NULL CHECK (tutar_kurus > 0),
                tarih VARCHAR(10) NOT NULL,
                aciklama VARCHAR(255) NOT NULL,
                asgari_alti_uyari BOOLEAN NOT NULL,
                eksi_bakiye_uyari BOOLEAN NOT NULL,
                tekrarlayan_islem_id INTEGER REFERENCES tekrarlayan_islemler(id) ON DELETE SET NULL,
                tekrar_donemi VARCHAR(10),
                olusturma_zamani VARCHAR(40) NOT NULL
            )
            """
        )
        conn.exec_driver_sql(
            "INSERT INTO kullanicilar VALUES (1, 'ayse', 'Ayse', 'Yilmaz', 'x', 'kullanici', '2026-12-01', '2026-12-01')"
        )
        conn.exec_driver_sql(
            "INSERT INTO hesaplar VALUES (1, 1, 'Cuzdan', 'nakit', 10000, NULL, 0, NULL, NULL, '2026-12-01')"
        )
        conn.exec_driver_sql(
            "INSERT INTO islemler VALUES (1, 1, 1, NULL, NULL, 'Market', 'gider', 'elle', 4500, '2026-12-02', 'Manav', 0, 0, NULL, NULL, '2026-12-02')"
        )

    try:
        sqlite_baglanti_ayarla(asama4_engine)
        sonuc = sqlite_semasini_guncelle(asama4_engine)
        assert sonuc["gecis_uygulandi"] is True

        # İkinci çağrı idempotent kalmalı.
        tekrar = sqlite_semasini_guncelle(asama4_engine)
        assert tekrar["gecis_uygulandi"] is False

        with asama4_engine.connect() as conn:
            tablo_info = conn.execute(text("PRAGMA table_info(islemler)")).fetchall()
            sutunlar = {row[1] for row in tablo_info}
            assert "kredi_ekstre_id" in sutunlar
            assert "hesap_adi_anlik" in sutunlar
            hesap_id_sutunu = next(row for row in tablo_info if row[1] == "hesap_id")
            assert int(hesap_id_sutunu[3]) == 0  # nullable olmalı

            fk_satirlari = conn.execute(
                text("PRAGMA foreign_key_list(islemler)")
            ).fetchall()
            assert any(
                row[2] == "hesaplar"
                and row[3] == "hesap_id"
                and str(row[6]).upper() == "SET NULL"
                for row in fk_satirlari
            )

            indeksler = {
                row[1]
                for row in conn.execute(text("PRAGMA index_list(islemler)")).fetchall()
            }
            assert "ux_islemler_kredi_faiz_ekstre" in indeksler
            korunan = conn.execute(
                text(
                    "SELECT tutar_kurus, kategori_adi_anlik, hesap_adi_anlik FROM islemler WHERE id = 1"
                )
            ).fetchone()
            assert korunan == (4500, "Market", "Cuzdan")
    finally:
        asama4_engine.dispose()
