"""Finans hesapları CRUD, ortak bakiye formülü, sahiplik (404) ve silme koruması testleri."""

from datetime import datetime, timezone

from sqlalchemy import select

from app.orm_modeller import IslemDB, KategoriDB


def _simdi() -> datetime:
    return datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)


def test_hesap_rotalari_kimliksiz_401_yonetici_403_doner(client, yonetici_token):
    assert client.get("/hesaplar").status_code == 401
    assert client.get("/hesaplar/ozet").status_code == 401

    yonetici_ust = {"Authorization": f"Bearer {yonetici_token}"}
    assert client.get("/hesaplar", headers=yonetici_ust).status_code == 403
    assert client.get("/hesaplar/ozet", headers=yonetici_ust).status_code == 403
    assert (
        client.post(
            "/hesaplar",
            headers=yonetici_ust,
            json={"ad": "Kart", "tur": "nakit", "acilisKurus": 0},
        ).status_code
        == 403
    )


def test_hesap_crud_ve_ortak_bakiye_formulu(client, kullanici_token):
    ust = {"Authorization": f"Bearer {kullanici_token}"}

    banka = client.post(
        "/hesaplar",
        headers=ust,
        json={"ad": "Vadesiz Banka", "tur": "banka", "acilisKurus": 500_000},
    )
    assert banka.status_code == 201
    banka_veri = banka.json()
    assert banka_veri["guncelBakiyeKurus"] == 500_000
    assert banka_veri["islemSayisi"] == 0

    kredi = client.post(
        "/hesaplar",
        headers=ust,
        json={"ad": "Axess", "tur": "kredi", "acilisKurus": 100_000},
    )
    assert kredi.status_code == 201
    kredi_veri = kredi.json()
    # Ortak bakiye formülü: acilis_kurus + gelir - gider (kredi için de pozitif açılış eklenir).
    assert kredi_veri["guncelBakiyeKurus"] == 100_000
    assert kredi_veri["islemSayisi"] == 0

    guncelle = client.put(
        f"/hesaplar/{banka_veri['id']}",
        headers=ust,
        json={"ad": "Maas Hesabi", "acilisKurus": 750_000},
    )
    assert guncelle.status_code == 200
    assert guncelle.json()["ad"] == "Maas Hesabi"
    assert guncelle.json()["guncelBakiyeKurus"] == 750_000

    negatif_acilis = client.post(
        "/hesaplar",
        headers=ust,
        json={"ad": "Hatali", "tur": "nakit", "acilisKurus": -100},
    )
    assert negatif_acilis.status_code == 422


def test_bakiye_kredi_gelir_borc_azaltma_eski_kredi_odemesi_ve_ozet(
    client, test_db_session_fabrikasi, tohum_kullanicilar, kullanici_token
):
    _, ayse, _ = tohum_kullanicilar
    ust = {"Authorization": f"Bearer {kullanici_token}"}

    # Ayse'nin tohumdaki 'Cuzdan' hesabı 100_000 kuruş açılış bakiyeli.
    cuzdan_id = client.get("/hesaplar", headers=ust).json()[0]["id"]
    kredi_id = client.post(
        "/hesaplar",
        headers=ust,
        json={"ad": "Maximum", "tur": "kredi", "acilisKurus": 0},
    ).json()["id"]

    db = test_db_session_fabrikasi()
    try:
        gider_kat = db.execute(select(KategoriDB)).scalar_one()
        gelir_kat = KategoriDB(
            kullanici_id=None,
            ad="Odeme Girisi",
            tur="gelir",
            olusturma_zamani=_simdi().isoformat(),
        )
        db.add(gelir_kat)
        db.flush()
        simdi_str = _simdi().isoformat()

        # Nakit: 100_000 - 160_000 - 100_000 (eski kredi_odemesi) = -160_000.
        db.add(
            IslemDB(
                kullanici_id=ayse.id,
                hesap_id=cuzdan_id,
                kategori_id=gider_kat.id,
                tur="gider",
                kaynak="elle",
                tutar_kurus=160_000,
                tarih="2026-12-05",
                aciklama="Acil odeme",
                olusturma_zamani=simdi_str,
            )
        )
        # Kredi: 0 - 300_000 (gider) + 50_000 (gelir) + 100_000 (eski kredi_odemesi) = -150_000.
        db.add(
            IslemDB(
                kullanici_id=ayse.id,
                hesap_id=kredi_id,
                kategori_id=gider_kat.id,
                tur="gider",
                kaynak="elle",
                tutar_kurus=300_000,
                tarih="2026-12-06",
                aciklama="Kart alisverisi",
                olusturma_zamani=simdi_str,
            )
        )
        db.add(
            IslemDB(
                kullanici_id=ayse.id,
                hesap_id=kredi_id,
                kategori_id=gelir_kat.id,
                tur="gelir",
                kaynak="elle",
                tutar_kurus=50_000,
                tarih="2026-12-07",
                aciklama="Kart iade/gelir",
                olusturma_zamani=simdi_str,
            )
        )
        db.add(
            IslemDB(
                kullanici_id=ayse.id,
                hesap_id=cuzdan_id,
                karsi_hesap_id=kredi_id,
                kategori_id=None,
                tur="kredi_odemesi",
                kaynak="kredi_odeme",
                tutar_kurus=100_000,
                tarih="2026-12-08",
                aciklama="Eski kart odemesi",
                olusturma_zamani=simdi_str,
            )
        )
        db.commit()
    finally:
        db.close()

    cuzdan_detay = client.get(f"/hesaplar/{cuzdan_id}", headers=ust).json()
    assert cuzdan_detay["guncelBakiyeKurus"] == -160_000
    assert cuzdan_detay["islemSayisi"] == 2

    kredi_detay = client.get(f"/hesaplar/{kredi_id}", headers=ust).json()
    assert kredi_detay["guncelBakiyeKurus"] == -150_000
    assert kredi_detay["islemSayisi"] == 3

    ozet = client.get("/hesaplar/ozet", headers=ust).json()
    assert ozet["nakitBankaToplamKurus"] == -160_000
    assert ozet["krediToplamKurus"] == -150_000
    assert ozet["netBakiyeKurus"] == -310_000
    assert ozet["hesapSayisi"] == 2


def test_baska_kullanicinin_hesabina_her_istek_404_doner(
    client, kullanici_token, ikinci_kullanici_token
):
    ayse_ust = {"Authorization": f"Bearer {kullanici_token}"}
    mehmet_ust = {"Authorization": f"Bearer {ikinci_kullanici_token}"}

    ayse_hesap_id = client.get("/hesaplar", headers=ayse_ust).json()[0]["id"]

    assert (
        client.get(f"/hesaplar/{ayse_hesap_id}", headers=mehmet_ust).status_code
        == 404
    )
    assert (
        client.put(
            f"/hesaplar/{ayse_hesap_id}",
            headers=mehmet_ust,
            json={"ad": "Ele Gecir", "acilisKurus": 0},
        ).status_code
        == 404
    )
    assert (
        client.delete(f"/hesaplar/{ayse_hesap_id}", headers=mehmet_ust).status_code
        == 404
    )
    assert (
        client.get(
            f"/hesaplar/{ayse_hesap_id}/islemler", headers=mehmet_ust
        ).status_code
        == 404
    )


def test_islem_veya_sablon_bagli_hesap_silinemez_409_bos_hesap_silinir_204(
    client, kullanici_token
):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    kat_id = client.get("/kategoriler?tur=gider", headers=ust).json()[0]["id"]

    # İşlem geçmişi olan hesap silinemez (409).
    islemli_id = client.get("/hesaplar", headers=ust).json()[0]["id"]
    assert (
        client.post(
            "/islemler",
            headers=ust,
            json={
                "hesapId": islemli_id,
                "kategoriId": kat_id,
                "tutarKurus": 25_000,
                "tarih": "2026-12-01",
                "aciklama": "Market fis",
            },
        ).status_code
        == 201
    )
    assert client.delete(f"/hesaplar/{islemli_id}", headers=ust).status_code == 409

    # Tekrarlayan şablona bağlı hesap da silinemez (409).
    sablonlu_id = client.post(
        "/hesaplar",
        headers=ust,
        json={"ad": "Sablon Banka", "tur": "banka", "acilisKurus": 50_000},
    ).json()["id"]
    assert (
        client.post(
            "/tekrarlayan-islemler",
            headers=ust,
            json={
                "hesapId": sablonlu_id,
                "kategoriId": kat_id,
                "tutarKurus": 10_000,
                "aciklama": "Abonelik",
                "baslangicTarihi": "2026-12-05",
            },
        ).status_code
        == 201
    )
    assert client.delete(f"/hesaplar/{sablonlu_id}", headers=ust).status_code == 409

    # Geçmiş işlem listesi okunabilir.
    gecmis = client.get(f"/hesaplar/{islemli_id}/islemler", headers=ust)
    assert gecmis.status_code == 200
    assert len(gecmis.json()) == 1

    # Boş hesap kalıcı silinebilir (204).
    bos_id = client.post(
        "/hesaplar",
        headers=ust,
        json={"ad": "Bos Hesap", "tur": "nakit", "acilisKurus": 0},
    ).json()["id"]
    assert client.delete(f"/hesaplar/{bos_id}", headers=ust).status_code == 204
    assert client.get(f"/hesaplar/{bos_id}", headers=ust).status_code == 404
