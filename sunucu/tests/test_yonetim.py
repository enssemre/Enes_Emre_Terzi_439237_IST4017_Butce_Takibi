"""Yönetici rolü yetki ayrımı, varsayılan kategori arşiv/geri yükleme ve gizlilik testleri."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.orm_modeller import IslemDB, KategoriDB
from app.servisler.arsiv_servisi import suresi_dolan_arsivleri_temizle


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


def test_yonetici_varsayilan_kategori_arsiv_geri_yukleme_ve_gecmis_koruma(
    client, test_db_session_fabrikasi, tohum_kullanicilar, yonetici_token, kullanici_token
):
    _, ayse, _ = tohum_kullanicilar
    yonetici_ust = {"Authorization": f"Bearer {yonetici_token}"}
    ayse_ust = {"Authorization": f"Bearer {kullanici_token}"}

    # Kullanıcıya özel kategori yönetici rotalarında gizlidir (404).
    db = test_db_session_fabrikasi()
    try:
        ozel_kat = KategoriDB(
            kullanici_id=ayse.id,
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
        headers=yonetici_ust,
        json={"ad": "Egitim", "tur": "gider"},
    )
    assert ekle.status_code == 201
    yeni_id = ekle.json()["id"]

    assert (
        client.post(
            "/yonetim/kategoriler",
            headers=yonetici_ust,
            json={"ad": "Egitim", "tur": "gider"},
        ).status_code
        == 409
    )

    guncelle = client.put(
        f"/yonetim/kategoriler/{yeni_id}",
        headers=yonetici_ust,
        json={"ad": "Kitap ve Egitim", "tur": "gider"},
    )
    assert guncelle.status_code == 200
    assert guncelle.json()["ad"] == "Kitap ve Egitim"

    # Kullanıcı bu varsayılan kategoriyle bir işlem kaydeder.
    hesap_id = client.get("/hesaplar", headers=ayse_ust).json()[0]["id"]
    islem = client.post(
        "/islemler",
        headers=ayse_ust,
        json={
            "hesapId": hesap_id,
            "kategoriId": yeni_id,
            "tutarKurus": 15_000,
            "tarih": "2026-12-08",
            "aciklama": "Ders kitabi",
        },
    )
    assert islem.status_code == 201
    islem_id = islem.json()["id"]

    # Yönetici DELETE isteği kalıcı silmez; güvenli biçimde arşivler.
    arsiv = client.delete(
        f"/yonetim/kategoriler/{yeni_id}",
        headers=yonetici_ust,
    )
    assert arsiv.status_code == 200
    arsiv_veri = arsiv.json()
    assert arsiv_veri["arsivlendiMi"] is True
    assert arsiv_veri["arsivlenmeZamani"] is not None

    # Arşivli varsayılan kategoriyle aynı ad/tür eklemek otomatik geri yükleme yapmaz -> 409.
    ayni_ad = client.post(
        "/yonetim/kategoriler",
        headers=yonetici_ust,
        json={"ad": "Kitap ve Egitim", "tur": "gider"},
    )
    assert ayni_ad.status_code == 409
    assert "geri yükleyin" in ayni_ad.json()["detail"].lower()

    # Arşivli varsayılan kategori yeni işlem/bütçede reddedilir (409).
    yeni_islem_red = client.post(
        "/islemler",
        headers=ayse_ust,
        json={
            "hesapId": hesap_id,
            "kategoriId": yeni_id,
            "tutarKurus": 5_000,
            "tarih": "2026-12-08",
            "aciklama": "Engellenmeli",
        },
    )
    assert yeni_islem_red.status_code == 409

    # Geçmiş işlem görünür kalır.
    gecmis = client.get(f"/islemler/{islem_id}", headers=ayse_ust)
    assert gecmis.status_code == 200
    assert gecmis.json()["kategoriAdi"] == "Kitap ve Egitim"
    assert gecmis.json()["kategoriArsivliMi"] is True

    # Aradan 60 gün geçse bile otomatik temizlik varsayılan kategoriyi kalıcı silmez.
    db = test_db_session_fabrikasi()
    try:
        sonuc = suresi_dolan_arsivleri_temizle(
            db, simdi=datetime.now(timezone.utc) + timedelta(days=60)
        )
        assert sonuc["kategori"] == 0
        assert db.get(KategoriDB, yeni_id) is not None
        assert db.get(IslemDB, islem_id) is not None
    finally:
        db.close()

    # Yönetici geri yükler -> yeniden işlem eklenebilir.
    geri = client.post(
        f"/yonetim/kategoriler/{yeni_id}/geri-yukle",
        headers=yonetici_ust,
    )
    assert geri.status_code == 200
    assert geri.json()["arsivlendiMi"] is False

    tekrar_islem = client.post(
        "/islemler",
        headers=ayse_ust,
        json={
            "hesapId": hesap_id,
            "kategoriId": yeni_id,
            "tutarKurus": 7_500,
            "tarih": "2026-12-08",
            "aciklama": "Geri yukleme sonrasi",
        },
    )
    assert tekrar_islem.status_code == 201

    # Yönetici kullanıcıya ait özel kategoriye dokunamaz (404).
    assert (
        client.put(
            f"/yonetim/kategoriler/{ozel_id}",
            headers=yonetici_ust,
            json={"ad": "Ele Gecir", "tur": "gider"},
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/yonetim/kategoriler/{ozel_id}",
            headers=yonetici_ust,
        ).status_code
        == 404
    )

    liste = client.get("/yonetim/kategoriler", headers=yonetici_ust)
    adlar = {k["ad"] for k in liste.json()}
    assert "Kisisel Hobi" not in adlar
    assert "Kitap ve Egitim" in adlar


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


def test_bagli_butceli_varsayilan_kategoride_tur_degisikligi_409_butcesizde_serbest(
    client, yonetici_token, kullanici_token
):
    yonetici_ust = {"Authorization": f"Bearer {yonetici_token}"}
    ayse_ust = {"Authorization": f"Bearer {kullanici_token}"}

    butceli_kat = client.post(
        "/yonetim/kategoriler",
        headers=yonetici_ust,
        json={"ad": "Faturalar", "tur": "gider"},
    )
    assert butceli_kat.status_code == 201
    butceli_id = butceli_kat.json()["id"]

    butce = client.post(
        "/butceler",
        headers=ayse_ust,
        json={"kategoriId": butceli_id, "ay": "2026-12", "sinirKurus": 90_000},
    )
    assert butce.status_code == 201

    # Bağlı bütçe varken gider -> gelir tür değişikliği 409 döner.
    tur_degisikligi = client.put(
        f"/yonetim/kategoriler/{butceli_id}",
        headers=yonetici_ust,
        json={"ad": "Faturalar", "tur": "gelir"},
    )
    assert tur_degisikligi.status_code == 409

    # Aynı türde ad değişikliği serbest kalır.
    ad_degisikligi = client.put(
        f"/yonetim/kategoriler/{butceli_id}",
        headers=yonetici_ust,
        json={"ad": "Ev Faturalari", "tur": "gider"},
    )
    assert ad_degisikligi.status_code == 200
    assert ad_degisikligi.json()["ad"] == "Ev Faturalari"

    # Bütçesi olmayan varsayılan kategoride tür değişikliği serbesttir.
    butcesiz_kat = client.post(
        "/yonetim/kategoriler",
        headers=yonetici_ust,
        json={"ad": "Yan Gelir", "tur": "gider"},
    )
    assert butcesiz_kat.status_code == 201
    butcesiz_id = butcesiz_kat.json()["id"]

    butcesiz_guncelle = client.put(
        f"/yonetim/kategoriler/{butcesiz_id}",
        headers=yonetici_ust,
        json={"ad": "Yan Gelir", "tur": "gelir"},
    )
    assert butcesiz_guncelle.status_code == 200
    assert butcesiz_guncelle.json()["tur"] == "gelir"
