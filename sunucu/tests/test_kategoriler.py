"""Kişisel kategori CRUD, doğrudan silmede işlem koruma ve bağlı bütçe tür değişikliği testleri."""

from datetime import datetime, timezone

from sqlalchemy import select

from app.orm_modeller import (
    ButceDB,
    IslemDB,
    KategoriDB,
    TekrarlayanIslemDB,
)


def test_kategori_yetki_sahiplik_ve_varsayilan_korumasi(
    client,
    test_db_session_fabrikasi,
    kullanici_token,
    ikinci_kullanici_token,
    yonetici_token,
):
    assert client.get("/kategoriler").status_code == 401
    assert (
        client.get(
            "/kategoriler",
            headers={"Authorization": f"Bearer {yonetici_token}"},
        ).status_code
        == 403
    )

    ayse_ust = {"Authorization": f"Bearer {kullanici_token}"}
    mehmet_ust = {"Authorization": f"Bearer {ikinci_kullanici_token}"}

    olustur = client.post(
        "/kategoriler",
        headers=ayse_ust,
        json={"ad": "Kahve", "tur": "gider"},
    )
    assert olustur.status_code == 201
    kat_id = olustur.json()["id"]

    # Mehmet Ayşe'nin kategorisini güncelleyemez/silemez -> 404.
    assert (
        client.put(
            f"/kategoriler/{kat_id}",
            headers=mehmet_ust,
            json={"ad": "Boz", "tur": "gider"},
        ).status_code
        == 404
    )
    assert (
        client.delete(f"/kategoriler/{kat_id}", headers=mehmet_ust).status_code == 404
    )

    # Normal kullanıcı varsayılan kategoriyi düzenleyemez/silemez -> 403.
    db = test_db_session_fabrikasi()
    try:
        varsayilan_id = db.execute(
            select(KategoriDB.id).where(KategoriDB.kullanici_id.is_(None))
        ).scalar_one()
    finally:
        db.close()

    assert (
        client.put(
            f"/kategoriler/{varsayilan_id}",
            headers=ayse_ust,
            json={"ad": "Degistir", "tur": "gider"},
        ).status_code
        == 403
    )
    assert (
        client.delete(f"/kategoriler/{varsayilan_id}", headers=ayse_ust).status_code
        == 403
    )


def test_kisisel_kategori_silinince_butce_ve_sablon_silinir_islemler_korunur(
    client, test_db_session_fabrikasi, tohum_kullanicilar, kullanici_token, ikinci_kullanici_token
):
    _, ayse, _ = tohum_kullanicilar
    ayse_ust = {"Authorization": f"Bearer {kullanici_token}"}
    mehmet_ust = {"Authorization": f"Bearer {ikinci_kullanici_token}"}

    ayse_hesap_id = client.get("/hesaplar", headers=ayse_ust).json()[0]["id"]
    mehmet_hesap = client.post(
        "/hesaplar",
        headers=mehmet_ust,
        json={"ad": "Mehmet Cuzdan", "tur": "nakit", "acilisKurus": 50_000},
    ).json()

    ayse_kat = client.post(
        "/kategoriler",
        headers=ayse_ust,
        json={"ad": "Hobi", "tur": "gider"},
    ).json()
    mehmet_kat = client.post(
        "/kategoriler",
        headers=mehmet_ust,
        json={"ad": "Mehmet Hobi", "tur": "gider"},
    ).json()

    ayse_islem = client.post(
        "/islemler",
        headers=ayse_ust,
        json={
            "hesapId": ayse_hesap_id,
            "kategoriId": ayse_kat["id"],
            "tutarKurus": 42_500,
            "tarih": "2026-12-04",
            "aciklama": "Maket seti",
        },
    ).json()
    mehmet_islem = client.post(
        "/islemler",
        headers=mehmet_ust,
        json={
            "hesapId": mehmet_hesap["id"],
            "kategoriId": mehmet_kat["id"],
            "tutarKurus": 11_000,
            "tarih": "2026-12-04",
            "aciklama": "Mehmet harcama",
        },
    ).json()

    client.post(
        "/butceler",
        headers=ayse_ust,
        json={"kategoriId": ayse_kat["id"], "ay": "2026-12", "sinirKurus": 80_000},
    )

    db = test_db_session_fabrikasi()
    try:
        db.add(
            TekrarlayanIslemDB(
                kullanici_id=ayse.id,
                hesap_id=ayse_hesap_id,
                kategori_id=ayse_kat["id"],
                tutar_kurus=20_000,
                aciklama="Hobi dergisi",
                siklik="aylik",
                baslangic_tarihi="2026-12-01",
                sonraki_tarih="2027-01-01",
                olusturma_zamani=datetime.now(timezone.utc).isoformat(),
            )
        )
        db.commit()
    finally:
        db.close()

    sil = client.delete(f"/kategoriler/{ayse_kat['id']}", headers=ayse_ust)
    assert sil.status_code == 204

    db = test_db_session_fabrikasi()
    try:
        assert db.get(KategoriDB, ayse_kat["id"]) is None
        assert (
            db.execute(
                select(ButceDB).where(ButceDB.kullanici_id == ayse.id)
            ).scalars().all()
            == []
        )
        assert (
            db.execute(
                select(TekrarlayanIslemDB).where(
                    TekrarlayanIslemDB.kullanici_id == ayse.id
                )
            ).scalars().all()
            == []
        )
        # Mehmet'in kategori ve işlemi etkilenmez.
        assert db.get(KategoriDB, mehmet_kat["id"]) is not None
        assert db.get(IslemDB, mehmet_islem["id"]) is not None
    finally:
        db.close()

    # Ayşe'nin tamamlanmış işlemi korunur ve kategori etiketi anlık adla döner.
    korunan = client.get(f"/islemler/{ayse_islem['id']}", headers=ayse_ust)
    assert korunan.status_code == 200
    veri = korunan.json()
    assert veri["tutarKurus"] == 42_500
    assert veri["tarih"] == "2026-12-04"
    assert veri["kategoriId"] is None
    assert veri["kategoriSilindiMi"] is True
    assert veri["kategoriAdi"] == "Silinmiş kategori: Hobi"

    # Hesap bakiyesi tamamlanmış gideri düşmeye devam eder (100_000 - 42_500).
    hesap_detay = client.get(f"/hesaplar/{ayse_hesap_id}", headers=ayse_ust).json()
    assert hesap_detay["guncelBakiyeKurus"] == 57_500


def test_bagli_butceli_kisisel_kategoride_tur_degisikligi_409_butcesizde_serbest(
    client, kullanici_token
):
    ust = {"Authorization": f"Bearer {kullanici_token}"}

    butceli_kat = client.post(
        "/kategoriler",
        headers=ust,
        json={"ad": "Yemek", "tur": "gider"},
    )
    assert butceli_kat.status_code == 201
    butceli_id = butceli_kat.json()["id"]

    butce = client.post(
        "/butceler",
        headers=ust,
        json={"kategoriId": butceli_id, "ay": "2026-12", "sinirKurus": 50_000},
    )
    assert butce.status_code == 201

    assert (
        client.put(
            f"/kategoriler/{butceli_id}",
            headers=ust,
            json={"ad": "Yemek", "tur": "gelir"},
        ).status_code
        == 409
    )

    ad_degisikligi = client.put(
        f"/kategoriler/{butceli_id}",
        headers=ust,
        json={"ad": "Disarda Yemek", "tur": "gider"},
    )
    assert ad_degisikligi.status_code == 200
    assert ad_degisikligi.json()["ad"] == "Disarda Yemek"

    butcesiz_kat = client.post(
        "/kategoriler",
        headers=ust,
        json={"ad": "Prim", "tur": "gider"},
    )
    assert butcesiz_kat.status_code == 201
    butcesiz_id = butcesiz_kat.json()["id"]

    butcesiz_guncelle = client.put(
        f"/kategoriler/{butcesiz_id}",
        headers=ust,
        json={"ad": "Prim", "tur": "gelir"},
    )
    assert butcesiz_guncelle.status_code == 200
    assert butcesiz_guncelle.json()["tur"] == "gelir"
