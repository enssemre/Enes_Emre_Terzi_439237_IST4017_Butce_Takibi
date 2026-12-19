"""E5 tekrarlayan işlemler: CRUD, vade bildirimi, onay/atlama tekilliği, arşiv ve kredi koruması."""

import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.exc import IntegrityError

from app.orm_modeller import (
    IslemDB,
    TekrarlayanDonemKaydiDB,
)
from app.sema_gecisi import sqlite_semasini_guncelle
from app.servisler.tekrarlayan_servisi import ay_ekle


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
        json={
            "ad": "Kart Tekrar",
            "tur": "kredi",
            "acilisKurus": 100_000,
            "krediLimitiKurus": 1_000_000,
        },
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


def test_tekrarlayan_yetki_sahiplik_ve_kredi_gelir_kisiti(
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

    assert (
        client.post(
            "/tekrarlayan-islemler",
            headers=ayse_ust,
            json={
                "hesapId": kredi_id,
                "kategoriId": gelir_kat_id,
                "tutarKurus": 100_000,
                "aciklama": "Karta gelir olmaz",
                "baslangicTarihi": "2026-12-05",
            },
        ).status_code
        == 422
    )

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


def test_tekrarlayan_arsiv_odeme_kaynagi_duzenleme_ve_gecmis_koruma(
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

    assert client.delete(f"/hesaplar/{banka_id}", headers=ust).status_code == 200
    assert (
        client.post(
            f"/tekrarlayan-islemler/{sablon_id}/onayla",
            headers=ust,
            json={"donem": "2026-12"},
        ).status_code
        == 409
    )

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

    assert client.delete(f"/kategoriler/{ozel_kat_id}", headers=ust).status_code == 200
    assert (
        client.post(
            f"/tekrarlayan-islemler/{sablon_id}/onayla",
            headers=ust,
            json={"donem": "2026-12"},
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/tekrarlayan-islemler/{sablon_id}/atla",
            headers=ust,
            json={"donem": "2026-12"},
        ).status_code
        == 409
    )

    assert (
        client.post(f"/kategoriler/{ozel_kat_id}/geri-yukle", headers=ust).status_code
        == 200
    )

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


def test_tekrarlayan_kredi_ekstresi_kapali_donemde_onay_409_atlama_serbest(
    client, kullanici_token
):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    _, _, kredi_id, gider_kat_id, _ = _hazirla(client, ust)

    assert (
        client.post(
            "/kredi-ekstreleri",
            headers=ust,
            json={
                "krediHesapId": kredi_id,
                "donem": "2026-11",
                "ekstreBorcuKurus": 100_000,
                "asgariOdemeKurus": 20_000,
                "sonOdemeTarihi": "2026-11-25",
                "aylikFaizOraniBp": 300,
            },
        ).status_code
        == 201
    )

    sablon_id = client.post(
        "/tekrarlayan-islemler",
        headers=ust,
        json={
            "hesapId": kredi_id,
            "kategoriId": gider_kat_id,
            "tutarKurus": 30_000,
            "aciklama": "Kart abonelik",
            "baslangicTarihi": "2026-11-10",
        },
    ).json()["id"]

    assert (
        client.post(
            f"/tekrarlayan-islemler/{sablon_id}/onayla",
            headers=ust,
            json={"donem": "2026-11"},
        ).status_code
        == 409
    )

    assert (
        client.post(
            f"/tekrarlayan-islemler/{sablon_id}/atla",
            headers=ust,
            json={"donem": "2026-11"},
        ).status_code
        == 200
    )
    acik_onay = client.post(
        f"/tekrarlayan-islemler/{sablon_id}/onayla",
        headers=ust,
        json={"donem": "2026-12"},
    )
    assert acik_onay.status_code == 201
    assert acik_onay.json()["onaylananDonem"] == "2026-12"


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
            anlik_ad = baglanti.execute(
                text("SELECT hesap_adi_anlik FROM tekrarlayan_islemler WHERE id = 1")
            ).scalar_one()
            assert anlik_ad == "Eski Banka"

        ikinci_sonuc = sqlite_semasini_guncelle(gecis_engine)
        assert ikinci_sonuc["gecis_uygulandi"] is False
    finally:
        gecis_engine.dispose()
