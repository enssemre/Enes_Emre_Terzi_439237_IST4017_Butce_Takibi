"""Profil düzenleme, şifre değiştirme, ilk hesap kurulumu ve E1 profil silme testleri."""

from sqlalchemy import select

from app.orm_modeller import HesapDB, KategoriDB, KullaniciDB


def test_profil_kimliksiz_401_ve_goruntuleme_200(client, kullanici_token):
    assert client.get("/profil").status_code == 401

    cevap = client.get(
        "/profil", headers={"Authorization": f"Bearer {kullanici_token}"}
    )
    assert cevap.status_code == 200
    veri = cevap.json()
    assert veri["kullaniciAdi"] == "ayse_test"
    assert veri["ilkKurulumTamam"] is True


def test_profil_guncelleme_ve_cakisma_409(
    client, kullanici_token, ikinci_kullanici_token
):
    basarili = client.patch(
        "/profil",
        headers={"Authorization": f"Bearer {kullanici_token}"},
        json={
            "ad": "Ayse Nur",
            "soyad": "Yilmazcan",
            "kullaniciAdi": "ayse_guncel",
        },
    )
    assert basarili.status_code == 200
    assert basarili.json()["kullaniciAdi"] == "ayse_guncel"

    cakisma = client.patch(
        "/profil",
        headers={"Authorization": f"Bearer {ikinci_kullanici_token}"},
        json={
            "ad": "Mehmet",
            "soyad": "Demir",
            "kullaniciAdi": "ayse_guncel",
        },
    )
    assert cakisma.status_code == 409


def test_sifre_degistirme_ve_yanlis_mevcut_sifre(client, kullanici_token):
    hatali = client.patch(
        "/profil/sifre",
        headers={"Authorization": f"Bearer {kullanici_token}"},
        json={
            "mevcutSifre": "yanlis123",
            "yeniSifre": "yeniParola123",
        },
    )
    assert hatali.status_code == 400

    basarili = client.patch(
        "/profil/sifre",
        headers={"Authorization": f"Bearer {kullanici_token}"},
        json={
            "mevcutSifre": "ayse1234",
            "yeniSifre": "yeniParola123",
        },
    )
    assert basarili.status_code == 200

    eski_giris = client.post(
        "/auth/token",
        data={"username": "ayse_test", "password": "ayse1234"},
    )
    assert eski_giris.status_code == 401

    yeni_giris = client.post(
        "/auth/token",
        data={"username": "ayse_test", "password": "yeniParola123"},
    )
    assert yeni_giris.status_code == 200


def test_ilk_hesap_zorunlu_kurulum_ve_yonetici_403(
    client, ikinci_kullanici_token, yonetici_token
):
    onceki = client.get(
        "/profil", headers={"Authorization": f"Bearer {ikinci_kullanici_token}"}
    )
    assert onceki.status_code == 200
    assert onceki.json()["ilkKurulumTamam"] is False

    yonetici_red = client.post(
        "/profil/ilk-hesap",
        headers={"Authorization": f"Bearer {yonetici_token}"},
        json={"ad": "Kart", "tur": "kredi", "acilisKurus": 0},
    )
    assert yonetici_red.status_code == 403

    olustur = client.post(
        "/profil/ilk-hesap",
        headers={"Authorization": f"Bearer {ikinci_kullanici_token}"},
        json={
            "ad": "Bonus Kart",
            "tur": "kredi",
            "acilisKurus": 0,
            "krediLimitiKurus": 1_500_000,
        },
    )
    assert olustur.status_code == 201
    assert olustur.json()["krediLimitiKurus"] == 1_500_000

    sonraki = client.get(
        "/profil", headers={"Authorization": f"Bearer {ikinci_kullanici_token}"}
    )
    assert sonraki.status_code == 200
    assert sonraki.json()["ilkKurulumTamam"] is True
    assert sonraki.json()["aktifHesapSayisi"] == 1


def test_e1_uygulama_yorumu_profil_silinince_tum_veriler_kalici_silinir(
    client, test_db_session_fabrikasi, kullanici_token, yonetici_token
):
    # Yönetici profili bu uç noktadan silinemez (403).
    yonetici_sil = client.delete(
        "/profil", headers={"Authorization": f"Bearer {yonetici_token}"}
    )
    assert yonetici_sil.status_code == 403

    sil = client.delete(
        "/profil", headers={"Authorization": f"Bearer {kullanici_token}"}
    )
    assert sil.status_code == 204

    # Silinen kullanıcının eski token'ı artık 401 döner.
    assert (
        client.get(
            "/profil", headers={"Authorization": f"Bearer {kullanici_token}"}
        ).status_code
        == 401
    )

    # Silinen kullanıcıya ait tüm hesaplar silinmiş, ancak varsayılan kategori ve
    # diğer kullanıcılar korunmuş olmalıdır.
    db = test_db_session_fabrikasi()
    try:
        ayse = db.execute(
            select(KullaniciDB).where(KullaniciDB.kullanici_adi == "ayse_test")
        ).scalar_one_or_none()
        assert ayse is None
        assert db.execute(select(HesapDB)).scalars().all() == []

        varsayilanlar = db.execute(
            select(KategoriDB).where(KategoriDB.kullanici_id.is_(None))
        ).scalars().all()
        assert len(varsayilanlar) == 1
        assert db.execute(select(KullaniciDB)).scalars().all() != []
    finally:
        db.close()
