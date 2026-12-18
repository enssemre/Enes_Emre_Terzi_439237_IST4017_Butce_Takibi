"""Kişisel kategori CRUD, 30 gün arşiv, geri yükleme, bağlı kayıt engeli ve kalıcı silme testleri."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.orm_modeller import (
    ButceDB,
    HesapDB,
    IslemDB,
    KategoriDB,
    TekrarlayanIslemDB,
)
from app.servisler.arsiv_servisi import suresi_dolan_arsivleri_temizle
from app.servisler.islem_servisi import IslemServisi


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

    # Mehmet Ayşe'nin kategorisini güncelleyemez/arşivleyemez/bağlı kayıtlarına bakamaz -> 404.
    assert (
        client.put(
            f"/kategoriler/{kat_id}",
            headers=mehmet_ust,
            json={"ad": "Boz", "tur": "gider"},
        ).status_code
        == 404
    )
    assert (
        client.delete(f"/kategoriler/{kat_id}", headers=mehmet_ust).status_code
        == 404
    )
    assert (
        client.get(
            f"/kategoriler/{kat_id}/bagli-kayitlar", headers=mehmet_ust
        ).status_code
        == 404
    )

    # Normal kullanıcı varsayılan kategoriyi düzenleyemez/arşivleyemez -> 403.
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
        client.delete(
            f"/kategoriler/{varsayilan_id}", headers=ayse_ust
        ).status_code
        == 403
    )


def test_kisisel_kategori_arsivleme_bagli_kayit_okuma_ve_geri_yukleme(
    client, test_db_session_fabrikasi, tohum_kullanicilar, kullanici_token
):
    _, ayse, _ = tohum_kullanicilar
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    hesap_id = client.get("/hesaplar", headers=ust).json()[0]["id"]

    kat_cevap = client.post(
        "/kategoriler",
        headers=ust,
        json={"ad": "Spor", "tur": "gider"},
    )
    assert kat_cevap.status_code == 201
    kat_id = kat_cevap.json()["id"]

    # İşlem, bütçe ve tekrarlayan işlem şablonu oluştur.
    islem = client.post(
        "/islemler",
        headers=ust,
        json={
            "hesapId": hesap_id,
            "kategoriId": kat_id,
            "tutarKurus": 30_000,
            "tarih": "2026-12-03",
            "aciklama": "Aylik salon",
        },
    )
    assert islem.status_code == 201

    butce = client.post(
        "/butceler",
        headers=ust,
        json={"kategoriId": kat_id, "ay": "2026-12", "sinirKurus": 50_000},
    )
    assert butce.status_code == 201
    butce_id = butce.json()["id"]

    db = test_db_session_fabrikasi()
    try:
        sablon = TekrarlayanIslemDB(
            kullanici_id=ayse.id,
            hesap_id=hesap_id,
            kategori_id=kat_id,
            tutar_kurus=30_000,
            aciklama="Salon aboneligi",
            siklik="aylik",
            baslangic_tarihi="2026-12-01",
            sonraki_tarih="2027-01-01",
            olusturma_zamani=datetime.now(timezone.utc).isoformat(),
        )
        db.add(sablon)
        db.commit()
        db.refresh(sablon)
        sablon_id = sablon.id
    finally:
        db.close()

    # Kategoriyi arşivle -> zaman alanları doldurulur.
    arsiv = client.delete(f"/kategoriler/{kat_id}", headers=ust)
    assert arsiv.status_code == 200
    arsiv_veri = arsiv.json()
    assert arsiv_veri["arsivlendiMi"] is True
    assert arsiv_veri["arsivlenmeZamani"] is not None
    assert arsiv_veri["kaliciSilmeZamani"] is not None

    # Arşivli kategori yeni işlem ve bütçe oluşturma/güncellemede reddedilir (409).
    assert (
        client.post(
            "/islemler",
            headers=ust,
            json={
                "hesapId": hesap_id,
                "kategoriId": kat_id,
                "tutarKurus": 10_000,
                "tarih": "2026-12-05",
                "aciklama": "Yeni",
            },
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/butceler",
            headers=ust,
            json={"kategoriId": kat_id, "ay": "2027-01", "sinirKurus": 60_000},
        ).status_code
        == 409
    )
    assert (
        client.put(
            f"/butceler/{butce_id}",
            headers=ust,
            json={"sinirKurus": 70_000},
        ).status_code
        == 409
    )
    assert (
        client.delete(f"/butceler/{butce_id}", headers=ust).status_code == 409
    )

    # Arşivli kategoriye bağlı tekrarlayan işlem yeni işlem üretemez (409).
    db = test_db_session_fabrikasi()
    try:
        with pytest.raises(HTTPException) as exc_info:
            IslemServisi(db, ayse.id).tekrarlayan_sablondan_islem_uret(
                sablon_id, "2027-01"
            )
        assert exc_info.value.status_code == 409
    finally:
        db.close()

    # Geçmiş bağlı kayıtlar ve bütçe listesi okunabilir kalır.
    bagli = client.get(f"/kategoriler/{kat_id}/bagli-kayitlar", headers=ust)
    assert bagli.status_code == 200
    assert bagli.json()["islemSayisi"] == 1
    assert len(bagli.json()["butceler"]) == 1
    assert len(bagli.json()["tekrarlayanlar"]) == 1

    # 30 gün dolmadan geri yüklenir.
    geri = client.post(f"/kategoriler/{kat_id}/geri-yukle", headers=ust)
    assert geri.status_code == 200
    assert geri.json()["arsivlendiMi"] is False

    # Geri yükleme sonrası tekrar işlem eklenebilir.
    yeni_islem = client.post(
        "/islemler",
        headers=ust,
        json={
            "hesapId": hesap_id,
            "kategoriId": kat_id,
            "tutarKurus": 5_000,
            "tarih": "2026-12-08",
            "aciklama": "Ekipman",
        },
    )
    assert yeni_islem.status_code == 201


def test_otuz_gun_dolunca_kategori_butce_sablon_silinir_tamamlanmis_islemler_korunur(
    client, test_db_session_fabrikasi, tohum_kullanicilar, kullanici_token, ikinci_kullanici_token
):
    _, ayse, mehmet = tohum_kullanicilar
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

    client.delete(f"/kategoriler/{ayse_kat['id']}", headers=ayse_ust)

    # 31 gün sonrasını simüle ederek kalıcı temizliği çalıştır.
    db = test_db_session_fabrikasi()
    try:
        temizlik = suresi_dolan_arsivleri_temizle(
            db,
            kullanici_id=None,
            simdi=datetime.now(timezone.utc) + timedelta(days=31),
        )
        assert temizlik["kategori"] == 1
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
        # Mehmet'in kategori ve işlemi kesinlikle etkilenmez.
        assert db.get(KategoriDB, mehmet_kat["id"]) is not None
        assert db.get(IslemDB, mehmet_islem["id"]) is not None
    finally:
        db.close()

    # Ayşe'nin tamamlanmış işlemi korunur ve kategori etiketi kurala uygun döner.
    korunan = client.get(f"/islemler/{ayse_islem['id']}", headers=ayse_ust)
    assert korunan.status_code == 200
    veri = korunan.json()
    assert veri["tutarKurus"] == 42_500
    assert veri["tarih"] == "2026-12-04"
    assert veri["kategoriId"] is None
    assert veri["kategoriSilindiMi"] is True
    assert veri["kategoriAdi"] == "Silinmiş kategori: Hobi"

    # Hesap bakiyesi de bu tamamlanmış gideri düşmeye devam eder (100_000 - 42_500).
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

    # Bağlı bütçe varken gider -> gelir tür değişikliği 409 döner.
    tur_degisikligi = client.put(
        f"/kategoriler/{butceli_id}",
        headers=ust,
        json={"ad": "Yemek", "tur": "gelir"},
    )
    assert tur_degisikligi.status_code == 409

    # Aynı türde ad değişikliği serbest kalır.
    ad_degisikligi = client.put(
        f"/kategoriler/{butceli_id}",
        headers=ust,
        json={"ad": "Disarda Yemek", "tur": "gider"},
    )
    assert ad_degisikligi.status_code == 200
    assert ad_degisikligi.json()["ad"] == "Disarda Yemek"

    # Bütçesi olmayan kişisel kategoride tür değişikliği serbesttir.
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
