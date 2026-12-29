"""E5 tekrarlayan işlemler: CRUD, vade bildirimi, onay/atlama tekilliği ve ödeme kaynağı güncelleme."""

import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

import app.tekrarlayan_gorev as tekrarlayan_gorev_modulu
from app.main import app
from app.orm_modeller import (
    HesapDB,
    IslemDB,
    KategoriDB,
    KullaniciDB,
    TekrarlayanDonemKaydiDB,
    TekrarlayanIslemDB,
)
from app.sema_gecisi import sqlite_semasini_guncelle
from app.servisler.tekrarlayan_servisi import (
    AZAMI_OTOMATIK_DONEM_TEK_TUR,
    ay_ekle,
    tek_sablon_otomatik_isle,
)
from app.tekrarlayan_gorev import tum_otomatik_tekrarlayanlari_isle
from app.veritabani import Base, sqlite_baglanti_ayarla


def _hazirla(client, ust):
    nakit_id = client.get("/hesaplar", headers=ust).json()[0]["id"]
    banka_id = client.post(
        "/hesaplar",
        headers=ust,
        json={"ad": "Vadesiz Banka", "tur": "banka", "acilisKurus": 500_000},
    ).json()["id"]
    kredi_id = client.post(
        "/hesaplar",
        headers=ust,
        json={"ad": "Kart Tekrar", "tur": "kredi", "acilisKurus": 100_000},
    ).json()["id"]
    gider_kat_id = client.get("/kategoriler?tur=gider", headers=ust).json()[0]["id"]
    gelir_kat_id = client.post(
        "/kategoriler",
        headers=ust,
        json={"ad": "Aylik Burs", "tur": "gelir"},
    ).json()["id"]
    return nakit_id, banka_id, kredi_id, gider_kat_id, gelir_kat_id


def test_ay_ekle_ay_sonu_gun_korumasi():
    assert ay_ekle("2026-01-31", "2026-01-31", 1) == "2026-02-28"
    assert ay_ekle("2026-02-28", "2026-01-31", 1) == "2026-03-31"
    assert ay_ekle("2026-03-31", "2026-01-31", 1) == "2026-04-30"
    assert ay_ekle("2026-12-15", "2026-12-15", 1) == "2027-01-15"


def test_tekrarlayan_yetki_sahiplik_ve_kredi_gelir_destegi(
    client, kullanici_token, ikinci_kullanici_token, yonetici_token
):
    assert client.get("/tekrarlayan-islemler").status_code == 401
    assert (
        client.get(
            "/tekrarlayan-islemler",
            headers={"Authorization": f"Bearer {yonetici_token}"},
        ).status_code
        == 403
    )

    ayse_ust = {"Authorization": f"Bearer {kullanici_token}"}
    mehmet_ust = {"Authorization": f"Bearer {ikinci_kullanici_token}"}
    nakit_id, banka_id, kredi_id, gider_kat_id, gelir_kat_id = _hazirla(
        client, ayse_ust
    )

    gelir_sablon = client.post(
        "/tekrarlayan-islemler",
        headers=ayse_ust,
        json={
            "hesapId": banka_id,
            "kategoriId": gelir_kat_id,
            "tutarKurus": 300_000,
            "aciklama": "Burs girisi",
            "baslangicTarihi": "2026-11-05",
        },
    )
    assert gelir_sablon.status_code == 201
    sablon_id = gelir_sablon.json()["id"]

    kredi_gelir = client.post(
        "/tekrarlayan-islemler",
        headers=ayse_ust,
        json={
            "hesapId": kredi_id,
            "kategoriId": gelir_kat_id,
            "tutarKurus": 100_000,
            "aciklama": "Kart duzenli odeme girisi",
            "baslangicTarihi": "2026-12-05",
        },
    )
    assert kredi_gelir.status_code == 201
    assert kredi_gelir.json()["kategoriTuru"] == "gelir"

    assert (
        client.post(
            "/tekrarlayan-islemler",
            headers=ayse_ust,
            json={
                "hesapId": kredi_id,
                "kategoriId": gider_kat_id,
                "tutarKurus": 50_000,
                "aciklama": "Muzik aboneligi",
                "baslangicTarihi": "2026-12-10",
            },
        ).status_code
        == 201
    )

    assert (
        client.post(
            f"/tekrarlayan-islemler/{sablon_id}/onayla",
            headers=mehmet_ust,
            json={"donem": "2026-11"},
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/tekrarlayan-islemler/{sablon_id}",
            headers=mehmet_ust,
        ).status_code
        == 404
    )
    assert nakit_id > 0


def test_tekrarlayan_gecikmis_en_eski_donem_onay_atla_ve_cift_istek_korumasi(
    client, test_db_session_fabrikasi, kullanici_token
):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    _, banka_id, _, gider_kat_id, _ = _hazirla(client, ust)

    sablon = client.post(
        "/tekrarlayan-islemler",
        headers=ust,
        json={
            "hesapId": banka_id,
            "kategoriId": gider_kat_id,
            "tutarKurus": 100_000,
            "aciklama": "Ev kirasi",
            "baslangicTarihi": "2026-10-05",
        },
    ).json()
    sablon_id = sablon["id"]

    bildirimler = client.get(
        "/tekrarlayan-islemler/vadesi-gelenler", headers=ust
    ).json()
    assert len(bildirimler) == 1
    assert bildirimler[0]["donem"] == "2026-10"
    assert bildirimler[0]["gecikmisDonemSayisi"] >= 3

    assert (
        client.post(
            f"/tekrarlayan-islemler/{sablon_id}/onayla",
            headers=ust,
            json={"donem": "2026-11"},
        ).status_code
        == 409
    )

    onay1 = client.post(
        f"/tekrarlayan-islemler/{sablon_id}/onayla",
        headers=ust,
        json={"donem": "2026-10"},
    )
    assert onay1.status_code == 201
    assert onay1.json()["onaylananDonem"] == "2026-10"
    assert onay1.json()["islem"]["kaynak"] == "tekrarlayan"
    assert onay1.json()["sablon"]["sonrakiTarih"] == "2026-11-05"
    assert (
        client.get(f"/hesaplar/{banka_id}", headers=ust).json()["guncelBakiyeKurus"]
        == 400_000
    )

    tekrar_onay = client.post(
        f"/tekrarlayan-islemler/{sablon_id}/onayla",
        headers=ust,
        json={"donem": "2026-10"},
    )
    assert tekrar_onay.status_code == 409
    assert (
        client.get(f"/hesaplar/{banka_id}", headers=ust).json()["guncelBakiyeKurus"]
        == 400_000
    )

    atla1 = client.post(
        f"/tekrarlayan-islemler/{sablon_id}/atla",
        headers=ust,
        json={"donem": "2026-11"},
    )
    assert atla1.status_code == 200
    assert atla1.json()["atlananDonem"] == "2026-11"
    assert atla1.json()["sablon"]["sonrakiTarih"] == "2026-12-05"
    assert (
        client.get(f"/hesaplar/{banka_id}", headers=ust).json()["guncelBakiyeKurus"]
        == 400_000
    )

    tekrar_atla = client.post(
        f"/tekrarlayan-islemler/{sablon_id}/atla",
        headers=ust,
        json={"donem": "2026-11"},
    )
    assert tekrar_atla.status_code == 409

    kalan = client.get(
        "/tekrarlayan-islemler/vadesi-gelenler", headers=ust
    ).json()
    assert len(kalan) == 1
    assert kalan[0]["donem"] == "2026-12"

    with test_db_session_fabrikasi() as db:
        islem_sayisi = db.scalar(
            select(func.count())
            .select_from(IslemDB)
            .where(IslemDB.tekrarlayan_islem_id == sablon_id)
        )
        assert islem_sayisi == 1

        mevcut_kayit = db.execute(
            select(TekrarlayanDonemKaydiDB).where(
                TekrarlayanDonemKaydiDB.tekrarlayan_islem_id == sablon_id,
                TekrarlayanDonemKaydiDB.donem == "2026-11",
            )
        ).scalar_one()
        assert mevcut_kayit.durum == "atlandi"

        db.add(
            TekrarlayanDonemKaydiDB(
                kullanici_id=mevcut_kayit.kullanici_id,
                tekrarlayan_islem_id=sablon_id,
                donem="2026-11",
                durum="atlandi",
                islem_id=None,
                olusturma_zamani="2026-12-20T00:00:00+00:00",
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()


def test_tekrarlayan_odeme_kaynagi_duzenleme_ve_gecmis_koruma(
    client, kullanici_token
):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    nakit_id, banka_id, _, gider_kat_id, _ = _hazirla(client, ust)

    ozel_kat_id = client.post(
        "/kategoriler",
        headers=ust,
        json={"ad": "AbonelikOzel", "tur": "gider"},
    ).json()["id"]

    sablon_id = client.post(
        "/tekrarlayan-islemler",
        headers=ust,
        json={
            "hesapId": banka_id,
            "kategoriId": ozel_kat_id,
            "tutarKurus": 40_000,
            "aciklama": "Dijital abonelik",
            "baslangicTarihi": "2026-11-05",
        },
    ).json()["id"]

    ilk_onay = client.post(
        f"/tekrarlayan-islemler/{sablon_id}/onayla",
        headers=ust,
        json={"donem": "2026-11"},
    )
    assert ilk_onay.status_code == 201
    eski_islem_id = ilk_onay.json()["islem"]["id"]

    # Şablona ve işleme bağlı hesap silinemez (409).
    assert client.delete(f"/hesaplar/{banka_id}", headers=ust).status_code == 409

    guncelle = client.put(
        f"/tekrarlayan-islemler/{sablon_id}",
        headers=ust,
        json={
            "hesapId": nakit_id,
            "kategoriId": ozel_kat_id,
            "tutarKurus": 45_000,
            "aciklama": "Dijital abonelik (yeni tutar)",
        },
    )
    assert guncelle.status_code == 200
    assert guncelle.json()["hesapId"] == nakit_id

    eski_islem = client.get(f"/islemler/{eski_islem_id}", headers=ust).json()
    assert eski_islem["hesapId"] == banka_id
    assert eski_islem["tutarKurus"] == 40_000
    assert eski_islem["aciklama"] == "Dijital abonelik"

    ikinci_onay = client.post(
        f"/tekrarlayan-islemler/{sablon_id}/onayla",
        headers=ust,
        json={"donem": "2026-12"},
    )
    assert ikinci_onay.status_code == 201
    assert ikinci_onay.json()["islem"]["hesapId"] == nakit_id
    assert ikinci_onay.json()["islem"]["tutarKurus"] == 45_000

    assert client.delete(f"/tekrarlayan-islemler/{sablon_id}", headers=ust).status_code == 204
    assert client.get(f"/islemler/{eski_islem_id}", headers=ust).status_code == 200
    assert gider_kat_id > 0


def test_tekrarlayan_islemler_eski_sqlite_sema_gecisi_hesap_adi_anlik_ekler(tmp_path):
    db_yolu = tmp_path / "eski_tekrarlayan.db"
    gecis_engine = create_engine(f"sqlite:///{db_yolu}")
    try:
        with gecis_engine.begin() as baglanti:
            baglanti.execute(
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
            baglanti.execute(
                text(
                    """
                    CREATE TABLE hesaplar (
                        id INTEGER PRIMARY KEY,
                        kullanici_id INTEGER NOT NULL REFERENCES kullanicilar(id) ON DELETE CASCADE,
                        ad VARCHAR(100) NOT NULL,
                        tur VARCHAR(20) NOT NULL,
                        acilis_kurus INTEGER NOT NULL DEFAULT 0,
                        kredi_limiti_kurus INTEGER,
                        arsivlendi_mi BOOLEAN NOT NULL DEFAULT 0,
                        arsivlenme_zamani VARCHAR(40),
                        kalici_silme_zamani VARCHAR(40),
                        olusturma_zamani VARCHAR(40) NOT NULL
                    )
                    """
                )
            )
            baglanti.execute(
                text(
                    """
                    CREATE TABLE kategoriler (
                        id INTEGER PRIMARY KEY,
                        kullanici_id INTEGER REFERENCES kullanicilar(id) ON DELETE CASCADE,
                        ad VARCHAR(80) NOT NULL,
                        tur VARCHAR(20) NOT NULL,
                        arsivlendi_mi BOOLEAN NOT NULL DEFAULT 0,
                        arsivlenme_zamani VARCHAR(40),
                        kalici_silme_zamani VARCHAR(40),
                        olusturma_zamani VARCHAR(40) NOT NULL
                    )
                    """
                )
            )
            baglanti.execute(
                text(
                    """
                    CREATE TABLE tekrarlayan_islemler (
                        id INTEGER PRIMARY KEY,
                        kullanici_id INTEGER NOT NULL REFERENCES kullanicilar(id) ON DELETE CASCADE,
                        hesap_id INTEGER REFERENCES hesaplar(id) ON DELETE SET NULL,
                        kategori_id INTEGER NOT NULL REFERENCES kategoriler(id) ON DELETE CASCADE,
                        tutar_kurus INTEGER NOT NULL,
                        aciklama VARCHAR(255) NOT NULL DEFAULT '',
                        siklik VARCHAR(20) NOT NULL DEFAULT 'aylik',
                        baslangic_tarihi VARCHAR(10) NOT NULL,
                        sonraki_tarih VARCHAR(10) NOT NULL,
                        aktif_mi BOOLEAN NOT NULL DEFAULT 1,
                        olusturma_zamani VARCHAR(40) NOT NULL
                    )
                    """
                )
            )
            baglanti.execute(
                text(
                    """
                    INSERT INTO kullanicilar VALUES
                    (1, 'eski', 'Eski', 'Kullanici', 'ozet', 'kullanici', '2026-01-01', '2026-01-01')
                    """
                )
            )
            baglanti.execute(
                text(
                    """
                    INSERT INTO hesaplar VALUES
                    (1, 1, 'Eski Banka', 'banka', 10000, NULL, 0, NULL, NULL, '2026-01-01')
                    """
                )
            )
            baglanti.execute(
                text(
                    """
                    INSERT INTO kategoriler VALUES
                    (1, NULL, 'Kira', 'gider', 0, NULL, NULL, '2026-01-01')
                    """
                )
            )
            baglanti.execute(
                text(
                    """
                    INSERT INTO tekrarlayan_islemler VALUES
                    (1, 1, 1, 1, 50000, 'Kira', 'aylik', '2026-11-01', '2026-11-01', 1, '2026-01-01')
                    """
                )
            )

        ilk_sonuc = sqlite_semasini_guncelle(gecis_engine)
        assert ilk_sonuc["gecis_uygulandi"] is True

        with gecis_engine.connect() as baglanti:
            anlik_ad, otomatik = baglanti.execute(
                text(
                    "SELECT hesap_adi_anlik, otomatik_olustur "
                    "FROM tekrarlayan_islemler WHERE id = 1"
                )
            ).one()
            assert anlik_ad == "Eski Banka"
            assert otomatik == 0

        ikinci_sonuc = sqlite_semasini_guncelle(gecis_engine)
        assert ikinci_sonuc["gecis_uygulandi"] is False
    finally:
        gecis_engine.dispose()


def test_ay_ekle_artik_yil_ve_otomatik_ay_sonu_korumasi(
    client, test_db_session_fabrikasi, kullanici_token
):
    assert ay_ekle("2028-01-31", "2028-01-31", 1) == "2028-02-29"
    assert ay_ekle("2028-02-29", "2028-01-31", 1) == "2028-03-31"
    assert ay_ekle("2028-03-31", "2028-01-31", 1) == "2028-04-30"

    ust = {"Authorization": f"Bearer {kullanici_token}"}
    _, banka_id, _, gider_kat_id, _ = _hazirla(client, ust)

    with test_db_session_fabrikasi() as db:
        kullanici = db.execute(
            select(KullaniciDB).where(KullaniciDB.kullanici_adi == "ayse_test")
        ).scalar_one()
        sablon = TekrarlayanIslemDB(
            kullanici_id=kullanici.id,
            hesap_id=banka_id,
            hesap_adi_anlik="Vadesiz Banka",
            kategori_id=gider_kat_id,
            tutar_kurus=10_000,
            aciklama="Artik yil abonelik",
            siklik="aylik",
            baslangic_tarihi="2028-01-31",
            sonraki_tarih="2028-01-31",
            aktif_mi=True,
            otomatik_olustur=True,
            olusturma_zamani=datetime.now(timezone.utc).isoformat(),
        )
        db.add(sablon)
        db.commit()
        sablon_id = sablon.id

        eklenen = tek_sablon_otomatik_isle(
            db, sablon_id, referans_tarih="2028-04-30"
        )
        assert eklenen == 4

        tarihler = (
            db.execute(
                select(IslemDB.tarih)
                .where(IslemDB.tekrarlayan_islem_id == sablon_id)
                .order_by(IslemDB.tarih.asc())
            )
            .scalars()
            .all()
        )
        assert tarihler == ["2028-01-31", "2028-02-29", "2028-03-31", "2028-04-30"]
        guncel = db.get(TekrarlayanIslemDB, sablon_id)
        assert guncel is not None
        assert guncel.sonraki_tarih == "2028-05-31"


def test_otomatik_tekrarlayan_bakiye_butce_ve_aylik_rapor(client, kullanici_token):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    _, banka_id, _, gider_kat_id, _ = _hazirla(client, ust)

    butce = client.post(
        "/butceler",
        headers=ust,
        json={"kategoriId": gider_kat_id, "ay": "2026-12", "sinirKurus": 100_000},
    )
    assert butce.status_code == 201

    sablon_yanit = client.post(
        "/tekrarlayan-islemler",
        headers=ust,
        json={
            "hesapId": banka_id,
            "kategoriId": gider_kat_id,
            "tutarKurus": 85_000,
            "aciklama": "Otomatik internet",
            "baslangicTarihi": "2026-12-01",
            "otomatikOlustur": True,
        },
    )
    assert sablon_yanit.status_code == 201
    sablon = sablon_yanit.json()
    assert sablon["otomatikOlustur"] is True
    assert sablon["sonrakiTarih"] == "2027-01-01"

    hesap = client.get(f"/hesaplar/{banka_id}", headers=ust).json()
    assert hesap["guncelBakiyeKurus"] == 415_000

    rapor = client.get("/raporlar/genel-bakis?ay=2026-12", headers=ust).json()
    assert rapor["aylikRapor"]["toplamGiderKurus"] == 85_000
    assert rapor["butceler"][0]["harcananKurus"] == 85_000
    assert rapor["butceler"][0]["yuzde"] == 85

    vadesi_gelenler = client.get(
        "/tekrarlayan-islemler/vadesi-gelenler", headers=ust
    ).json()
    assert vadesi_gelenler == []


def test_otomatik_tekrarlayan_tekillik_ve_manuel_onay_409(
    client, test_db_session_fabrikasi, kullanici_token
):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    _, banka_id, _, gider_kat_id, _ = _hazirla(client, ust)

    sablon_id = client.post(
        "/tekrarlayan-islemler",
        headers=ust,
        json={
            "hesapId": banka_id,
            "kategoriId": gider_kat_id,
            "tutarKurus": 25_000,
            "aciklama": "Otomatik muzik",
            "baslangicTarihi": "2026-12-02",
            "otomatikOlustur": True,
        },
    ).json()["id"]

    ikinci_tur = tum_otomatik_tekrarlayanlari_isle(
        test_db_session_fabrikasi, referans_tarih="2026-12-20"
    )
    assert ikinci_tur["olusturulan_islem"] == 0

    manuel_onay = client.post(
        f"/tekrarlayan-islemler/{sablon_id}/onayla",
        headers=ust,
        json={"donem": "2026-12"},
    )
    assert manuel_onay.status_code == 409

    with test_db_session_fabrikasi() as db:
        kayitlar = (
            db.execute(
                select(TekrarlayanDonemKaydiDB).where(
                    TekrarlayanDonemKaydiDB.tekrarlayan_islem_id == sablon_id
                )
            )
            .scalars()
            .all()
        )
        assert len(kayitlar) == 1
        assert kayitlar[0].durum == "otomatik"
        islem_adedi = db.scalar(
            select(func.count())
            .select_from(IslemDB)
            .where(IslemDB.tekrarlayan_islem_id == sablon_id)
        )
        assert islem_adedi == 1


def test_otomatik_tekrarlayan_eszamanli_calisma_cift_kayit_olusturmaz(tmp_path):
    db_yolu = tmp_path / "eszamanli_e5.db"
    dosya_engine = create_engine(
        f"sqlite:///{db_yolu}", connect_args={"check_same_thread": False}
    )
    sqlite_baglanti_ayarla(dosya_engine)
    Base.metadata.create_all(dosya_engine)
    fabrika = sessionmaker(bind=dosya_engine)
    try:
        simdi = datetime.now(timezone.utc).isoformat()
        with fabrika() as db:
            kullanici = KullaniciDB(
                kullanici_adi="eszamanli_u",
                ad="Test",
                soyad="Es",
                sifre_ozeti="ozet",
                rol="kullanici",
                olusturma_zamani=simdi,
                guncelleme_zamani=simdi,
            )
            db.add(kullanici)
            db.flush()
            hesap = HesapDB(
                kullanici_id=kullanici.id,
                ad="Banka",
                tur="banka",
                acilis_kurus=200_000,
                olusturma_zamani=simdi,
            )
            kategori = KategoriDB(
                kullanici_id=None,
                ad="Faturalar",
                tur="gider",
                olusturma_zamani=simdi,
            )
            db.add_all([hesap, kategori])
            db.flush()
            sablon = TekrarlayanIslemDB(
                kullanici_id=kullanici.id,
                hesap_id=hesap.id,
                hesap_adi_anlik="Banka",
                kategori_id=kategori.id,
                tutar_kurus=30_000,
                aciklama="Eszamanli kira",
                siklik="aylik",
                baslangic_tarihi="2026-12-01",
                sonraki_tarih="2026-12-01",
                aktif_mi=True,
                otomatik_olustur=True,
                olusturma_zamani=simdi,
            )
            db.add(sablon)
            db.commit()
            sablon_id = sablon.id

        def _calistir(_):
            return tum_otomatik_tekrarlayanlari_isle(
                fabrika, referans_tarih="2026-12-15"
            )

        with ThreadPoolExecutor(max_workers=2) as havuz:
            sonuclar = list(havuz.map(_calistir, [1, 2]))

        assert sum(s["olusturulan_islem"] for s in sonuclar) == 1

        with fabrika() as db:
            islem_sayisi = db.scalar(
                select(func.count())
                .select_from(IslemDB)
                .where(IslemDB.tekrarlayan_islem_id == sablon_id)
            )
            assert islem_sayisi == 1
    finally:
        dosya_engine.dispose()


def test_otomatik_tekrarlayan_duraklatilan_islenmez_etkinlestirilince_islenir(
    client, test_db_session_fabrikasi, kullanici_token
):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    _, banka_id, _, gider_kat_id, _ = _hazirla(client, ust)

    sablon_id = client.post(
        "/tekrarlayan-islemler",
        headers=ust,
        json={
            "hesapId": banka_id,
            "kategoriId": gider_kat_id,
            "tutarKurus": 15_000,
            "aciklama": "Duraklatilabilir oto",
            "baslangicTarihi": "2027-02-01",
            "otomatikOlustur": True,
        },
    ).json()["id"]

    duraklat = client.patch(
        f"/tekrarlayan-islemler/{sablon_id}/durum",
        headers=ust,
        json={"aktifMi": False},
    )
    assert duraklat.status_code == 200
    assert duraklat.json()["aktifMi"] is False

    with test_db_session_fabrikasi() as db:
        sablon = db.get(TekrarlayanIslemDB, sablon_id)
        assert sablon is not None
        sablon.baslangic_tarihi = "2026-12-01"
        sablon.sonraki_tarih = "2026-12-01"
        db.commit()

    sonuc = tum_otomatik_tekrarlayanlari_isle(
        test_db_session_fabrikasi, referans_tarih="2026-12-20"
    )
    assert sonuc["olusturulan_islem"] == 0

    etkinlestir = client.patch(
        f"/tekrarlayan-islemler/{sablon_id}/durum",
        headers=ust,
        json={"aktifMi": True},
    )
    assert etkinlestir.status_code == 200
    assert etkinlestir.json()["sonrakiTarih"] == "2027-01-01"

    with test_db_session_fabrikasi() as db:
        islem_sayisi = db.scalar(
            select(func.count())
            .select_from(IslemDB)
            .where(IslemDB.tekrarlayan_islem_id == sablon_id)
        )
        assert islem_sayisi == 1


def test_manuel_sablon_otomatik_gorevden_etkilenmez(
    client, test_db_session_fabrikasi, kullanici_token
):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    _, banka_id, _, gider_kat_id, _ = _hazirla(client, ust)

    sablon_id = client.post(
        "/tekrarlayan-islemler",
        headers=ust,
        json={
            "hesapId": banka_id,
            "kategoriId": gider_kat_id,
            "tutarKurus": 20_000,
            "aciklama": "Manuel onayli kira",
            "baslangicTarihi": "2026-12-01",
            "otomatikOlustur": False,
        },
    ).json()["id"]

    sonuc = tum_otomatik_tekrarlayanlari_isle(
        test_db_session_fabrikasi, referans_tarih="2026-12-25"
    )
    assert sonuc["olusturulan_islem"] == 0

    bekleyenler = client.get(
        "/tekrarlayan-islemler/vadesi-gelenler", headers=ust
    ).json()
    assert len(bekleyenler) == 1
    assert bekleyenler[0]["sablonId"] == sablon_id


def test_otomatik_tekrarlayan_24_donem_siniri_sonraki_turda_tamamlanir(
    client, test_db_session_fabrikasi, kullanici_token
):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    _, banka_id, _, gider_kat_id, _ = _hazirla(client, ust)

    with test_db_session_fabrikasi() as db:
        kullanici = db.execute(
            select(KullaniciDB).where(KullaniciDB.kullanici_adi == "ayse_test")
        ).scalar_one()
        sablon = TekrarlayanIslemDB(
            kullanici_id=kullanici.id,
            hesap_id=banka_id,
            hesap_adi_anlik="Vadesiz Banka",
            kategori_id=gider_kat_id,
            tutar_kurus=1_000,
            aciklama="27 aylik gecikme",
            siklik="aylik",
            baslangic_tarihi="2024-01-10",
            sonraki_tarih="2024-01-10",
            aktif_mi=True,
            otomatik_olustur=True,
            olusturma_zamani=datetime.now(timezone.utc).isoformat(),
        )
        db.add(sablon)
        db.commit()
        sablon_id = sablon.id

    ilk_tur = tum_otomatik_tekrarlayanlari_isle(
        test_db_session_fabrikasi, referans_tarih="2026-03-15"
    )
    assert ilk_tur["olusturulan_islem"] == AZAMI_OTOMATIK_DONEM_TEK_TUR

    ikinci_tur = tum_otomatik_tekrarlayanlari_isle(
        test_db_session_fabrikasi, referans_tarih="2026-03-15"
    )
    assert ikinci_tur["olusturulan_islem"] == 3

    ucuncu_tur = tum_otomatik_tekrarlayanlari_isle(
        test_db_session_fabrikasi, referans_tarih="2026-03-15"
    )
    assert ucuncu_tur["olusturulan_islem"] == 0

    with test_db_session_fabrikasi() as db:
        toplam = db.scalar(
            select(func.count())
            .select_from(IslemDB)
            .where(IslemDB.tekrarlayan_islem_id == sablon_id)
        )
        assert toplam == 27


def test_otomatik_tekrarlayan_baslangic_yakalama_ve_periyodik_dongu(
    test_db_session_fabrikasi, tohum_kullanicilar
):
    _, kullanici, _ = tohum_kullanicilar
    simdi = datetime.now(timezone.utc).isoformat()
    with test_db_session_fabrikasi() as db:
        hesap = db.execute(
            select(HesapDB).where(HesapDB.kullanici_id == kullanici.id)
        ).scalar_one()
        kat = db.execute(
            select(KategoriDB).where(KategoriDB.kullanici_id.is_(None))
        ).scalar_one()
        sablon_baslangic = TekrarlayanIslemDB(
            kullanici_id=kullanici.id,
            hesap_id=hesap.id,
            hesap_adi_anlik=hesap.ad,
            kategori_id=kat.id,
            tutar_kurus=5_000,
            aciklama="Acilista yakala",
            siklik="aylik",
            baslangic_tarihi="2026-12-01",
            sonraki_tarih="2026-12-01",
            aktif_mi=True,
            otomatik_olustur=True,
            olusturma_zamani=simdi,
        )
        db.add(sablon_baslangic)
        db.commit()
        baslangic_id = sablon_baslangic.id
        hesap_id = hesap.id
        kat_id = kat.id

    app.state.session_fabrikasi = test_db_session_fabrikasi
    app.state.tekrarlayan_kontrol_aralik_saniye = 0.05
    try:
        with TestClient(app) as tc:
            assert tc.get("/").status_code == 200
            with test_db_session_fabrikasi() as db:
                assert (
                    db.scalar(
                        select(func.count())
                        .select_from(IslemDB)
                        .where(IslemDB.tekrarlayan_islem_id == baslangic_id)
                    )
                    == 1
                )
                periyodik = TekrarlayanIslemDB(
                    kullanici_id=kullanici.id,
                    hesap_id=hesap_id,
                    hesap_adi_anlik="Cuzdan",
                    kategori_id=kat_id,
                    tutar_kurus=7_000,
                    aciklama="Periyodik yakala",
                    siklik="aylik",
                    baslangic_tarihi="2026-12-02",
                    sonraki_tarih="2026-12-02",
                    aktif_mi=True,
                    otomatik_olustur=True,
                    olusturma_zamani=simdi,
                )
                db.add(periyodik)
                db.commit()
                periyodik_id = periyodik.id

            bitis = time.monotonic() + 2.0
            bulundu = False
            while time.monotonic() < bitis:
                with test_db_session_fabrikasi() as db:
                    adet = db.scalar(
                        select(func.count())
                        .select_from(IslemDB)
                        .where(IslemDB.tekrarlayan_islem_id == periyodik_id)
                    )
                    if adet == 1:
                        bulundu = True
                        break
                time.sleep(0.05)
            assert bulundu is True
    finally:
        app.state.session_fabrikasi = None
        app.state.tekrarlayan_kontrol_aralik_saniye = None


def test_otomatik_tekrarlayan_hata_izolasyonu_ve_yeniden_deneme(
    test_db_session_fabrikasi, tohum_kullanicilar, monkeypatch
):
    _, kullanici, _ = tohum_kullanicilar
    simdi = datetime.now(timezone.utc).isoformat()
    with test_db_session_fabrikasi() as db:
        hesap = db.execute(
            select(HesapDB).where(HesapDB.kullanici_id == kullanici.id)
        ).scalar_one()
        kat = db.execute(
            select(KategoriDB).where(KategoriDB.kullanici_id.is_(None))
        ).scalar_one()
        bozuk = TekrarlayanIslemDB(
            kullanici_id=kullanici.id,
            hesap_id=hesap.id,
            hesap_adi_anlik=hesap.ad,
            kategori_id=kat.id,
            tutar_kurus=2_000,
            aciklama="Ilk hata",
            siklik="aylik",
            baslangic_tarihi="2026-12-01",
            sonraki_tarih="2026-12-01",
            aktif_mi=True,
            otomatik_olustur=True,
            olusturma_zamani=simdi,
        )
        saglam = TekrarlayanIslemDB(
            kullanici_id=kullanici.id,
            hesap_id=hesap.id,
            hesap_adi_anlik=hesap.ad,
            kategori_id=kat.id,
            tutar_kurus=3_000,
            aciklama="Saglam sablon",
            siklik="aylik",
            baslangic_tarihi="2026-12-02",
            sonraki_tarih="2026-12-02",
            aktif_mi=True,
            otomatik_olustur=True,
            olusturma_zamani=simdi,
        )
        db.add_all([bozuk, saglam])
        db.commit()
        bozuk_id = bozuk.id
        saglam_id = saglam.id

    gercek_isle = tekrarlayan_gorev_modulu.tek_sablon_otomatik_isle
    hata_sayaci = {"ilk": True}

    def _sarmalayici(db, sablon_id, **kwargs):
        if sablon_id == bozuk_id and hata_sayaci["ilk"]:
            hata_sayaci["ilk"] = False
            raise RuntimeError("Gecici test hatasi")
        return gercek_isle(db, sablon_id, **kwargs)

    monkeypatch.setattr(
        tekrarlayan_gorev_modulu, "tek_sablon_otomatik_isle", _sarmalayici
    )

    ilk_sonuc = tum_otomatik_tekrarlayanlari_isle(
        test_db_session_fabrikasi, referans_tarih="2026-12-20"
    )
    assert ilk_sonuc["hatali_sablon"] == 1
    assert ilk_sonuc["olusturulan_islem"] == 1

    ikinci_sonuc = tum_otomatik_tekrarlayanlari_isle(
        test_db_session_fabrikasi, referans_tarih="2026-12-20"
    )
    assert ikinci_sonuc["hatali_sablon"] == 0
    assert ikinci_sonuc["olusturulan_islem"] == 1

    with test_db_session_fabrikasi() as db:
        assert (
            db.scalar(
                select(func.count())
                .select_from(IslemDB)
                .where(IslemDB.tekrarlayan_islem_id == bozuk_id)
            )
            == 1
        )
        assert (
            db.scalar(
                select(func.count())
                .select_from(IslemDB)
                .where(IslemDB.tekrarlayan_islem_id == saglam_id)
            )
            == 1
        )


def test_tekrarlayan_sadece_otomatik_olustur_eksik_gecis(tmp_path):
    db_yolu = tmp_path / "eksik_otomatik.db"
    gecis_engine = create_engine(f"sqlite:///{db_yolu}")
    try:
        with gecis_engine.begin() as baglanti:
            baglanti.execute(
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
            baglanti.execute(
                text(
                    """
                    CREATE TABLE hesaplar (
                        id INTEGER PRIMARY KEY,
                        kullanici_id INTEGER NOT NULL REFERENCES kullanicilar(id) ON DELETE CASCADE,
                        ad VARCHAR(100) NOT NULL,
                        tur VARCHAR(20) NOT NULL,
                        acilis_kurus INTEGER NOT NULL DEFAULT 0,
                        olusturma_zamani VARCHAR(40) NOT NULL
                    )
                    """
                )
            )
            baglanti.execute(
                text(
                    """
                    CREATE TABLE kategoriler (
                        id INTEGER PRIMARY KEY,
                        kullanici_id INTEGER REFERENCES kullanicilar(id) ON DELETE CASCADE,
                        ad VARCHAR(80) NOT NULL,
                        tur VARCHAR(20) NOT NULL,
                        olusturma_zamani VARCHAR(40) NOT NULL
                    )
                    """
                )
            )
            baglanti.execute(
                text(
                    """
                    CREATE UNIQUE INDEX ux_kategoriler_kullanici_ad_tur
                    ON kategoriler (kullanici_id, ad, tur)
                    WHERE kullanici_id IS NOT NULL
                    """
                )
            )
            baglanti.execute(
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
                        tekrarlayan_islem_id INTEGER,
                        tekrar_donemi VARCHAR(10),
                        olusturma_zamani VARCHAR(40) NOT NULL
                    )
                    """
                )
            )
            baglanti.execute(
                text(
                    """
                    CREATE TABLE tekrarlayan_islemler (
                        id INTEGER PRIMARY KEY,
                        kullanici_id INTEGER NOT NULL REFERENCES kullanicilar(id) ON DELETE CASCADE,
                        hesap_id INTEGER REFERENCES hesaplar(id) ON DELETE SET NULL,
                        hesap_adi_anlik VARCHAR(100),
                        kategori_id INTEGER NOT NULL REFERENCES kategoriler(id) ON DELETE CASCADE,
                        tutar_kurus INTEGER NOT NULL,
                        aciklama VARCHAR(255) NOT NULL DEFAULT '',
                        siklik VARCHAR(20) NOT NULL DEFAULT 'aylik',
                        baslangic_tarihi VARCHAR(10) NOT NULL,
                        sonraki_tarih VARCHAR(10) NOT NULL,
                        aktif_mi BOOLEAN NOT NULL DEFAULT 1,
                        olusturma_zamani VARCHAR(40) NOT NULL
                    )
                    """
                )
            )
            baglanti.execute(
                text(
                    """
                    INSERT INTO kullanicilar VALUES
                    (1, 'eski', 'Eski', 'Kullanici', 'ozet', 'kullanici', '2026-01-01', '2026-01-01')
                    """
                )
            )
            baglanti.execute(
                text(
                    """
                    INSERT INTO hesaplar VALUES
                    (1, 1, 'Banka', 'banka', 10000, '2026-01-01')
                    """
                )
            )
            baglanti.execute(
                text(
                    """
                    INSERT INTO kategoriler VALUES
                    (1, NULL, 'Kira', 'gider', '2026-01-01')
                    """
                )
            )
            baglanti.execute(
                text(
                    """
                    INSERT INTO tekrarlayan_islemler VALUES
                    (1, 1, 1, 'Banka', 1, 50000, 'Kira', 'aylik', '2026-11-01', '2026-11-01', 1, '2026-01-01')
                    """
                )
            )

        ilk = sqlite_semasini_guncelle(gecis_engine)
        assert ilk["gecis_uygulandi"] is True
        with gecis_engine.connect() as baglanti:
            oto = baglanti.execute(
                text("SELECT otomatik_olustur FROM tekrarlayan_islemler WHERE id = 1")
            ).scalar_one()
            assert oto == 0
        ikinci = sqlite_semasini_guncelle(gecis_engine)
        assert ikinci["gecis_uygulandi"] is False
    finally:
        gecis_engine.dispose()
