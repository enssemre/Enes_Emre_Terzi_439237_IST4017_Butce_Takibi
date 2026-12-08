"""Yönetici rolü yetki ayrımı ve kişisel veri gizliliği testleri."""

from datetime import datetime, timezone

from app.orm_modeller import KategoriDB


def test_yonetim_rotalari_kimliksiz_401_kullanici_403_doner(
    client, kullanici_token
):
    assert client.get("/yonetim/kategoriler").status_code == 401
    assert client.get("/yonetim/ozet").status_code == 401

    assert (
        client.get(
            "/yonetim/kategoriler",
            headers={"Authorization": f"Bearer {kullanici_token}"},
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/yonetim/ozet",
            headers={"Authorization": f"Bearer {kullanici_token}"},
        ).status_code
        == 403
    )


def test_yonetici_varsayilan_kategori_crud_ve_ozel_kategoriye_erisim_engeli(
    client, test_db_session_fabrikasi, tohum_kullanicilar, yonetici_token
):
    _, kullanici, _ = tohum_kullanicilar
    db = test_db_session_fabrikasi()
    try:
        ozel_kat = KategoriDB(
            kullanici_id=kullanici.id,
            ad="Kisisel Hobi",
            tur="gider",
            olusturma_zamani=datetime.now(timezone.utc).isoformat(),
        )
        db.add(ozel_kat)
        db.commit()
        db.refresh(ozel_kat)
        ozel_id = ozel_kat.id
    finally:
        db.close()

    ekle = client.post(
        "/yonetim/kategoriler",
        headers={"Authorization": f"Bearer {yonetici_token}"},
        json={"ad": "Egitim", "tur": "gider"},
    )
    assert ekle.status_code == 201
    yeni_id = ekle.json()["id"]

    # Aynı varsayılan kategori tekrar eklenemez (409).
    tekrar = client.post(
        "/yonetim/kategoriler",
        headers={"Authorization": f"Bearer {yonetici_token}"},
        json={"ad": "Egitim", "tur": "gider"},
    )
    assert tekrar.status_code == 409

    guncelle = client.put(
        f"/yonetim/kategoriler/{yeni_id}",
        headers={"Authorization": f"Bearer {yonetici_token}"},
        json={"ad": "Kitap ve Egitim", "tur": "gider"},
    )
    assert guncelle.status_code == 200
    assert guncelle.json()["ad"] == "Kitap ve Egitim"

    # Yönetici liste yalnızca varsayılan kategorileri döndürür, kullanıcı kategorisi sızmaz.
    liste = client.get(
        "/yonetim/kategoriler",
        headers={"Authorization": f"Bearer {yonetici_token}"},
    )
    assert liste.status_code == 200
    adlar = {k["ad"] for k in liste.json()}
    assert "Kisisel Hobi" not in adlar
    assert "Kitap ve Egitim" in adlar

    # Yönetici kullanıcıya ait özel kategoriyi güncelleyemez veya silemez (404).
    assert (
        client.put(
            f"/yonetim/kategoriler/{ozel_id}",
            headers={"Authorization": f"Bearer {yonetici_token}"},
            json={"ad": "Ele Gecir", "tur": "gider"},
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/yonetim/kategoriler/{ozel_id}",
            headers={"Authorization": f"Bearer {yonetici_token}"},
        ).status_code
        == 404
    )

    sil = client.delete(
        f"/yonetim/kategoriler/{yeni_id}",
        headers={"Authorization": f"Bearer {yonetici_token}"},
    )
    assert sil.status_code == 204


def test_yonetim_ozet_yalnizca_anonim_sayilar_doner(client, yonetici_token):
    cevap = client.get(
        "/yonetim/ozet",
        headers={"Authorization": f"Bearer {yonetici_token}"},
    )
    assert cevap.status_code == 200
    veri = cevap.json()
    assert set(veri.keys()) == {
        "toplamKullaniciSayisi",
        "standartKullaniciSayisi",
        "yoneticiSayisi",
        "varsayilanKategoriSayisi",
        "toplamHesapSayisi",
        "toplamIslemSayisi",
    }
    assert veri["toplamKullaniciSayisi"] == 3
    assert veri["standartKullaniciSayisi"] == 2
    assert veri["yoneticiSayisi"] == 1
    assert veri["toplamHesapSayisi"] == 1
