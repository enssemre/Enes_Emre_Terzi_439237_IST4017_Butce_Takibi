"""Kayıt, OAuth2 token girişi ve sayfa yenileme oturum sürekliliği testleri."""

from datetime import datetime, timedelta, timezone

import jwt

from app.ayarlar import get_ayarlar


def test_kayit_basarili_ilk_hesap_ile_ve_epostasiz(client):
    cevap = client.post(
        "/auth/kayit",
        json={
            "ad": "Zeynep",
            "soyad": "Kaya",
            "kullaniciAdi": "zeynep_k",
            "sifre": "gucluParola123",
            "rol": "yonetici",  # Rol alanı dışarıdan enjekte edilememeli.
            "ilkHesap": {
                "ad": "Banka Hesabim",
                "tur": "banka",
                "acilisKurus": 250000,
            },
        },
    )
    assert cevap.status_code == 201
    veri = cevap.json()
    assert veri["kullaniciAdi"] == "zeynep_k"
    assert veri["ad"] == "Zeynep"
    assert veri["soyad"] == "Kaya"
    assert veri["rol"] == "kullanici"
    assert veri["aktifHesapSayisi"] == 1
    assert veri["ilkKurulumTamam"] is True
    assert "eposta" not in veri
    assert "sifre" not in veri
    assert "sifreOzeti" not in veri


def test_kayit_ayni_kullanici_adi_409_doner(client):
    govde = {
        "ad": "Ali",
        "soyad": "Can",
        "kullaniciAdi": "alican",
        "sifre": "parola1234",
    }
    ilk = client.post("/auth/kayit", json=govde)
    assert ilk.status_code == 201

    ikinci = client.post("/auth/kayit", json=govde)
    assert ikinci.status_code == 409


def test_kayit_kisa_ve_72_bayt_ustu_sifre_422_doner(client):
    kisa = client.post(
        "/auth/kayit",
        json={
            "ad": "Ali",
            "soyad": "Can",
            "kullaniciAdi": "alican_kisa",
            "sifre": "123",
        },
    )
    assert kisa.status_code == 422

    uzun = client.post(
        "/auth/kayit",
        json={
            "ad": "Ali",
            "soyad": "Can",
            "kullaniciAdi": "alican_uzun",
            "sifre": "ü" * 40,  # 80 UTF-8 bayt > 72 bayt bcrypt sınırı
        },
    )
    assert uzun.status_code == 422


def test_token_giris_ve_sayfa_yenilemede_oturum_koruma(client):
    kayit = client.post(
        "/auth/kayit",
        json={
            "ad": "Emre",
            "soyad": "Yildiz",
            "kullaniciAdi": "emrey",
            "sifre": "parola1234",
            "ilkHesap": {
                "ad": "Cuzdan",
                "tur": "nakit",
                "acilisKurus": 50000,
            },
        },
    )
    assert kayit.status_code == 201

    giris = client.post(
        "/auth/token",
        data={"username": "emrey", "password": "parola1234"},
    )
    assert giris.status_code == 200
    token_veri = giris.json()
    assert token_veri["token_type"] == "bearer"
    token = token_veri["access_token"]

    # Sayfa yenilendiğinde istemci saklanan token ile GET /profil üzerinden oturumu doğrular.
    yenileme_cevap = client.get(
        "/profil", headers={"Authorization": f"Bearer {token}"}
    )
    assert yenileme_cevap.status_code == 200
    profil = yenileme_cevap.json()
    assert profil["kullaniciAdi"] == "emrey"
    assert profil["ilkKurulumTamam"] is True


def test_yanlis_sifre_ve_gecersiz_token_401_doner(client, tohum_kullanicilar):
    yanlis_sifre = client.post(
        "/auth/token",
        data={"username": "ayse_test", "password": "yanlis_parola"},
    )
    assert yanlis_sifre.status_code == 401

    olmayan_kullanici = client.post(
        "/auth/token",
        data={"username": "olmayan", "password": "parola123"},
    )
    assert olmayan_kullanici.status_code == 401

    gecersiz_token = client.get(
        "/profil", headers={"Authorization": "Bearer gecersiz.jwt.token"}
    )
    assert gecersiz_token.status_code == 401

    ayarlar = get_ayarlar()
    suresi_dolmus = jwt.encode(
        {
            "sub": "1",
            "rol": "kullanici",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=5),
        },
        ayarlar.secret_key,
        algorithm=ayarlar.algorithm,
    )
    suresi_dolmus_cevap = client.get(
        "/profil", headers={"Authorization": f"Bearer {suresi_dolmus}"}
    )
    assert suresi_dolmus_cevap.status_code == 401
