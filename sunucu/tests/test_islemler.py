"""İşlem CRUD, kategori türünden devralma, süzgeçleme, sayfalama ve sahiplik testleri."""

from datetime import datetime, timezone

from app.orm_modeller import KategoriDB


def test_islem_crud_tur_belirleme_ve_kredi_gelir_gider(
    client, test_db_session_fabrikasi, kullanici_token
):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    nakit_id = client.get("/hesaplar", headers=ust).json()[0]["id"]
    kredi_id = client.post(
        "/hesaplar",
        headers=ust,
        json={"ad": "Kart", "tur": "kredi", "acilisKurus": 0},
    ).json()["id"]

    db = test_db_session_fabrikasi()
    try:
        gelir_kat = KategoriDB(
            kullanici_id=None,
            ad="Maas",
            tur="gelir",
            olusturma_zamani=datetime.now(timezone.utc).isoformat(),
        )
        db.add(gelir_kat)
        db.commit()
        db.refresh(gelir_kat)
        gelir_kat_id = gelir_kat.id
    finally:
        db.close()

    gider_kat_id = client.get("/kategoriler?tur=gider", headers=ust).json()[0][
        "id"
    ]

    # Kredi hesabına gelir kaydedilmesi borcu azaltır (bakiyeyi 0'a yaklaştırır).
    kart_gelir_baslangic = client.post(
        "/islemler",
        headers=ust,
        json={
            "hesapId": kredi_id,
            "kategoriId": gelir_kat_id,
            "tutarKurus": 10_000,
            "tarih": "2026-12-08",
            "aciklama": "Kart odeme/iade girisi",
        },
    )
    assert kart_gelir_baslangic.status_code == 201
    assert kart_gelir_baslangic.json()["tur"] == "gelir"
    kredi_ara = client.get(f"/hesaplar/{kredi_id}", headers=ust).json()
    assert kredi_ara["guncelBakiyeKurus"] == 10_000
    assert (
        client.delete(
            f"/islemler/{kart_gelir_baslangic.json()['id']}", headers=ust
        ).status_code
        == 204
    )

    # Sıfır veya taşan tutar reddedilir (422).
    assert (
        client.post(
            "/islemler",
            headers=ust,
            json={
                "hesapId": nakit_id,
                "kategoriId": gider_kat_id,
                "tutarKurus": 0,
                "tarih": "2026-12-08",
            },
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/islemler",
            headers=ust,
            json={
                "hesapId": nakit_id,
                "kategoriId": gider_kat_id,
                "tutarKurus": 1_000_000_000_001,
                "tarih": "2026-12-08",
            },
        ).status_code
        == 422
    )

    # Nakit bakiyeyi (100_000) aşan gider ortak bakiye formülüyle kaydedilir.
    gider = client.post(
        "/islemler",
        headers=ust,
        json={
            "hesapId": nakit_id,
            "kategoriId": gider_kat_id,
            "tutarKurus": 120_000,
            "tarih": "2026-12-08",
            "aciklama": "Buyuk harcama",
        },
    )
    assert gider.status_code == 201
    assert gider.json()["tur"] == "gider"
    assert (
        client.get(f"/hesaplar/{nakit_id}", headers=ust).json()["guncelBakiyeKurus"]
        == -20_000
    )

    # Kredi kartı gideri bakiyeyi negatif yönde azaltır (borcu artırır).
    kart_gider = client.post(
        "/islemler",
        headers=ust,
        json={
            "hesapId": kredi_id,
            "kategoriId": gider_kat_id,
            "tutarKurus": 45_000,
            "tarih": "2026-12-09",
            "aciklama": "Kart harcama",
        },
    )
    assert kart_gider.status_code == 201
    kredi_detay = client.get(f"/hesaplar/{kredi_id}", headers=ust).json()
    assert kredi_detay["guncelBakiyeKurus"] == -45_000

    # Kredi kartı geliri borcu azaltır (-45_000 + 15_000 = -30_000).
    kart_gelir = client.post(
        "/islemler",
        headers=ust,
        json={
            "hesapId": kredi_id,
            "kategoriId": gelir_kat_id,
            "tutarKurus": 15_000,
            "tarih": "2026-12-10",
            "aciklama": "Kart borc azaltma",
        },
    )
    assert kart_gelir.status_code == 201
    assert (
        client.get(f"/hesaplar/{kredi_id}", headers=ust).json()["guncelBakiyeKurus"]
        == -30_000
    )
    assert (
        client.delete(f"/islemler/{kart_gelir.json()['id']}", headers=ust).status_code
        == 204
    )

    # Güncelleme ve silme.
    guncelle = client.put(
        f"/islemler/{kart_gider.json()['id']}",
        headers=ust,
        json={
            "hesapId": kredi_id,
            "kategoriId": gider_kat_id,
            "tutarKurus": 30_000,
            "tarih": "2026-12-09",
            "aciklama": "Guncel harcama",
        },
    )
    assert guncelle.status_code == 200
    assert (
        client.get(f"/hesaplar/{kredi_id}", headers=ust).json()["guncelBakiyeKurus"]
        == -30_000
    )

    sil = client.delete(f"/islemler/{kart_gider.json()['id']}", headers=ust)
    assert sil.status_code == 204
    assert (
        client.get(f"/hesaplar/{kredi_id}", headers=ust).json()["guncelBakiyeKurus"]
        == 0
    )


def test_islem_filtreleme_sayfalama_ve_sahiplik_404(
    client, kullanici_token, ikinci_kullanici_token
):
    ayse_ust = {"Authorization": f"Bearer {kullanici_token}"}
    mehmet_ust = {"Authorization": f"Bearer {ikinci_kullanici_token}"}

    ayse_hesap_id = client.get("/hesaplar", headers=ayse_ust).json()[0]["id"]
    mehmet_hesap_id = client.post(
        "/hesaplar",
        headers=mehmet_ust,
        json={"ad": "Mehmet Nakit", "tur": "nakit", "acilisKurus": 50_000},
    ).json()["id"]
    gider_kat_id = client.get("/kategoriler?tur=gider", headers=ayse_ust).json()[
        0
    ]["id"]

    for gun in range(1, 6):
        client.post(
            "/islemler",
            headers=ayse_ust,
            json={
                "hesapId": ayse_hesap_id,
                "kategoriId": gider_kat_id,
                "tutarKurus": gun * 1_000,
                "tarih": f"2026-12-0{gun}",
                "aciklama": f"Kayit {gun}",
            },
        )

    mehmet_islem = client.post(
        "/islemler",
        headers=mehmet_ust,
        json={
            "hesapId": mehmet_hesap_id,
            "kategoriId": gider_kat_id,
            "tutarKurus": 9_900,
            "tarih": "2026-12-03",
            "aciklama": "Mehmet kayit",
        },
    ).json()

    # Sayfalama ve X-Toplam-Kayit başlığı.
    sayfa1 = client.get("/islemler?sayfa=1&boyut=2", headers=ayse_ust)
    assert sayfa1.status_code == 200
    assert sayfa1.headers["x-toplam-kayit"] == "5"
    assert len(sayfa1.json()) == 2
    assert sayfa1.json()[0]["tarih"] == "2026-12-05"

    # Tarih aralığı filtresi Mehmet'in aynı tarihli kaydını içermez.
    filtreli = client.get(
        "/islemler?baslangic=2026-12-02&bitis=2026-12-04", headers=ayse_ust
    )
    assert filtreli.status_code == 200
    assert filtreli.headers["x-toplam-kayit"] == "3"
    assert all(i["aciklama"] != "Mehmet kayit" for i in filtreli.json())

    # Başkasının işlemine okuma, güncelleme, silme ve yabancı hesaba işlem ekleme 404.
    assert (
        client.get(
            f"/islemler/{mehmet_islem['id']}", headers=ayse_ust
        ).status_code
        == 404
    )
    assert (
        client.put(
            f"/islemler/{mehmet_islem['id']}",
            headers=ayse_ust,
            json={
                "hesapId": ayse_hesap_id,
                "kategoriId": gider_kat_id,
                "tutarKurus": 1_000,
                "tarih": "2026-12-03",
            },
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/islemler/{mehmet_islem['id']}", headers=ayse_ust
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/islemler",
            headers=ayse_ust,
            json={
                "hesapId": mehmet_hesap_id,
                "kategoriId": gider_kat_id,
                "tutarKurus": 1_000,
                "tarih": "2026-12-03",
            },
        ).status_code
        == 404
    )
