"""Genel Bakış birleşik pano, kullanıcı sahipliği, çift sayım ve kredi faizi testleri."""

from sqlalchemy import event

from app.servisler.rapor_servisi import RaporServisi


def test_genel_bakis_yetki_ve_ay_dogrulamasi(
    client, kullanici_token, yonetici_token
):
    assert client.get("/raporlar/genel-bakis?ay=2026-12").status_code == 401
    assert (
        client.get(
            "/raporlar/genel-bakis?ay=2026-12",
            headers={"Authorization": f"Bearer {yonetici_token}"},
        ).status_code
        == 403
    )

    ust = {"Authorization": f"Bearer {kullanici_token}"}
    assert client.get("/raporlar/genel-bakis?ay=2026-13", headers=ust).status_code == 422
    assert client.get("/raporlar/genel-bakis?ay=2026-1", headers=ust).status_code == 422


def test_genel_bakis_sahiplik_ay_bagimsizligi_eksi_bakiye_ve_kredi_kurallari(
    client, test_db_session_fabrikasi, kullanici_token, ikinci_kullanici_token
):
    ayse_ust = {"Authorization": f"Bearer {kullanici_token}"}
    mehmet_ust = {"Authorization": f"Bearer {ikinci_kullanici_token}"}

    # Ayşe'nin ilk kurulum nakit hesabı (100_000 kr = 1.000 TL)
    ayse_nakit_id = client.get("/hesaplar", headers=ayse_ust).json()[0]["id"]
    ayse_banka_id = client.post(
        "/hesaplar",
        headers=ayse_ust,
        json={"ad": "Ayse Banka", "tur": "banka", "acilisKurus": 500_000},
    ).json()["id"]
    ayse_kredi_id = client.post(
        "/hesaplar",
        headers=ayse_ust,
        json={
            "ad": "Ayse Kart",
            "tur": "kredi",
            "acilisKurus": 0,
            "krediLimitiKurus": 1_000_000,
        },
    ).json()["id"]
    arsivli_banka_id = client.post(
        "/hesaplar",
        headers=ayse_ust,
        json={"ad": "Arsivlenecek", "tur": "banka", "acilisKurus": 50_000},
    ).json()["id"]
    assert client.delete(f"/hesaplar/{arsivli_banka_id}", headers=ayse_ust).status_code == 200

    # Kategoriler
    gider_kat_id = client.get("/kategoriler?tur=gider", headers=ayse_ust).json()[0]["id"]
    gelir_kat_id = client.post(
        "/kategoriler",
        headers=ayse_ust,
        json={"ad": "Maas Ozel", "tur": "gelir"},
    ).json()["id"]

    # 2026-11: Kredi kartıyla 200_000 kr harcama, ekstre, 100_000 ödeme ve %3 devir faizi (3_000 kr -> 2026-12-01)
    assert (
        client.post(
            "/islemler",
            headers=ayse_ust,
            json={
                "hesapId": ayse_kredi_id,
                "kategoriId": gider_kat_id,
                "tutarKurus": 200_000,
                "tarih": "2026-11-10",
                "aciklama": "Kasim kart harcama",
            },
        ).status_code
        == 201
    )
    ekstre_id = client.post(
        "/kredi-ekstreleri",
        headers=ayse_ust,
        json={
            "krediHesapId": ayse_kredi_id,
            "donem": "2026-11",
            "ekstreBorcuKurus": 200_000,
            "asgariOdemeKurus": 40_000,
            "sonOdemeTarihi": "2026-11-25",
            "aylikFaizOraniBp": 300,
        },
    ).json()["id"]
    assert (
        client.post(
            f"/kredi-ekstreleri/{ekstre_id}/odeme",
            headers=ayse_ust,
            json={
                "odemeHesapId": ayse_banka_id,
                "odemeTipi": "ozel",
                "tutarKurus": 100_000,
                "tarih": "2026-11-20",
            },
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/kredi-ekstreleri/{ekstre_id}/faiz-uygula", headers=ayse_ust
        ).status_code
        == 200
    )

    # 2026-12: Bankaya 1_000_000 gelir; Nakit hesaptan 160_000 gider (-60_000 eksi bakiye)
    assert (
        client.post(
            "/islemler",
            headers=ayse_ust,
            json={
                "hesapId": ayse_banka_id,
                "kategoriId": gelir_kat_id,
                "tutarKurus": 1_000_000,
                "tarih": "2026-12-02",
                "aciklama": "Aralik maas",
            },
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/islemler",
            headers=ayse_ust,
            json={
                "hesapId": ayse_nakit_id,
                "kategoriId": gider_kat_id,
                "tutarKurus": 160_000,
                "tarih": "2026-12-05",
                "aciklama": "Aralik market",
            },
        ).status_code
        == 201
    )

    # 2026-12 bütçesi (%80 -> 160_000 / 200_000)
    assert (
        client.post(
            "/butceler",
            headers=ayse_ust,
            json={"kategoriId": gider_kat_id, "ay": "2026-12", "sinirKurus": 200_000},
        ).status_code
        == 201
    )

    # İkinci kullanıcı Mehmet aynı ayda büyük tutarlar ekler -> Ayşe'ye asla karışmamalı
    mehmet_banka_id = client.post(
        "/hesaplar",
        headers=mehmet_ust,
        json={"ad": "Mehmet Banka", "tur": "banka", "acilisKurus": 9_000_000},
    ).json()["id"]
    mehmet_kat_id = client.get("/kategoriler?tur=gider", headers=mehmet_ust).json()[0]["id"]
    assert (
        client.post(
            "/islemler",
            headers=mehmet_ust,
            json={
                "hesapId": mehmet_banka_id,
                "kategoriId": mehmet_kat_id,
                "tutarKurus": 777_000,
                "tarih": "2026-12-08",
                "aciklama": "Mehmet ozel",
            },
        ).status_code
        == 201
    )

    # 1) Aralık (2026-12) Genel Bakış kontrolü
    aralik_cevap = client.get("/raporlar/genel-bakis?ay=2026-12", headers=ayse_ust)
    assert aralik_cevap.status_code == 200
    aralik = aralik_cevap.json()

    assert aralik["ay"] == "2026-12"
    assert aralik["aylikRapor"]["toplamGelirKurus"] == 1_000_000
    # 160_000 gider + 3_000 devir faizi = 163_000 (kredi ödemesi dahil değil)
    assert aralik["aylikRapor"]["toplamGiderKurus"] == 163_000
    assert aralik["aylikRapor"]["netKurus"] == 837_000
    aralik_kalemler = {
        k["kategoriAdi"]: k["toplamKurus"]
        for k in aralik["aylikRapor"]["kategoriler"]
    }
    assert aralik_kalemler == {
        "Maas Ozel": 1_000_000,
        "Market": 160_000,
        "Kredi Faizi": 3_000,
    }

    # Güncel varlık / borç özeti:
    # Nakit (-60_000) + Banka (500_000 - 100_000 + 1_000_000 = 1_400_000) = 1_340_000
    # Eksi bakiye borcu = 60_000 (net hesaplamada yalnızca bir kez yer alır!)
    # Kredi borcu = 200_000 - 100_000 + 3_000 = 103_000
    # Net bakiye = 1_340_000 - 103_000 = 1_237_000
    ozet = aralik["hesapOzeti"]
    assert ozet["nakitBankaToplamKurus"] == 1_340_000
    assert ozet["eksiBakiyeBorcKurus"] == 60_000
    assert ozet["krediBorcuKurus"] == 103_000
    assert ozet["netBakiyeKurus"] == 1_237_000
    assert len(aralik["hesaplar"]) == 3
    assert all(h["id"] != arsivli_banka_id for h in aralik["hesaplar"])

    # Bütçe & son işlemler seçili aya bağlıdır
    assert len(aralik["butceler"]) == 1
    assert aralik["butceler"][0]["yuzde"] == 80
    assert len(aralik["sonIslemler"]) == 3
    assert all(i["tarih"].startswith("2026-12") for i in aralik["sonIslemler"])
    assert all("Mehmet" not in i["aciklama"] for i in aralik["sonIslemler"])

    # 2) Kasım (2026-11) Genel Bakış: aylık veriler Kasım'a geçer, güncel bakiye/kredi borcu değişmez
    kasim_cevap = client.get("/raporlar/genel-bakis?ay=2026-11", headers=ayse_ust)
    assert kasim_cevap.status_code == 200, kasim_cevap.text
    kasim = kasim_cevap.json()
    assert kasim["aylikRapor"]["toplamGelirKurus"] == 0
    assert kasim["aylikRapor"]["toplamGiderKurus"] == 200_000
    assert kasim["aylikRapor"]["netKurus"] == -200_000
    assert kasim["butceler"] == []
    assert len(kasim["sonIslemler"]) == 2
    assert all(i["tarih"].startswith("2026-11") for i in kasim["sonIslemler"])
    assert kasim["hesapOzeti"] == ozet

    # 3) Boş ay (2025-02 — 28 günlük Şubat ayı dahil)
    bos_cevap = client.get("/raporlar/genel-bakis?ay=2025-02", headers=ayse_ust)
    assert bos_cevap.status_code == 200
    bos = bos_cevap.json()
    assert bos["aylikRapor"]["toplamGelirKurus"] == 0
    assert bos["aylikRapor"]["toplamGiderKurus"] == 0
    assert bos["aylikRapor"]["netKurus"] == 0
    assert bos["aylikRapor"]["kategoriler"] == []
    assert bos["butceler"] == []
    assert bos["sonIslemler"] == []
    assert bos["hesapOzeti"] == ozet

    # 4) E3 tek SQL SUM/GROUP BY sorgusu garantisi korunur
    db = test_db_session_fabrikasi()
    try:
        sqller: list[str] = []

        def _izle(_c, _cur, stmt, _p, _ctx, _em):
            sqller.append(stmt)

        event.listen(db.bind, "before_cursor_execute", _izle)
        RaporServisi(db, kullanici_id=2).aylik_kategori_toplamlari("2026-12")
        event.remove(db.bind, "before_cursor_execute", _izle)
        selectler = [s for s in sqller if s.lstrip().upper().startswith("SELECT")]
        assert len(selectler) == 1
        assert "SUM(" in selectler[0].upper()
        assert "GROUP BY" in selectler[0].upper()
    finally:
        db.close()
