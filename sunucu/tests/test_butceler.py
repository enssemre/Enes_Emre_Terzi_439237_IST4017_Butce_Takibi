"""Aylık gider bütçesi, bileşik UniqueConstraint (409) ve E3 tek SQL SUM/GROUP BY raporu testleri."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import event, select

from app.orm_modeller import ButceDB, IslemDB, KategoriDB
from app.servisler.arsiv_servisi import suresi_dolan_arsivleri_temizle


def test_butce_gider_zorunlulugu_ay_dogrulamasi_ve_409_tekillik(
    client, test_db_session_fabrikasi, kullanici_token, ikinci_kullanici_token
):
    ayse_ust = {"Authorization": f"Bearer {kullanici_token}"}
    mehmet_ust = {"Authorization": f"Bearer {ikinci_kullanici_token}"}

    db = test_db_session_fabrikasi()
    try:
        gelir_kat = KategoriDB(
            kullanici_id=None,
            ad="Maas",
            tur="gelir",
            olusturma_zamani=datetime.now(timezone.utc).isoformat(),
        )
        gider_kat = db.execute(
            select(KategoriDB).where(KategoriDB.tur == "gider")
        ).scalar_one()
        db.add(gelir_kat)
        db.commit()
        db.refresh(gelir_kat)
        gelir_id = gelir_kat.id
        gider_id = gider_kat.id
    finally:
        db.close()

    # Gelir kategorisine bütçe reddedilir (422).
    assert (
        client.post(
            "/butceler",
            headers=ayse_ust,
            json={"kategoriId": gelir_id, "ay": "2026-12", "sinirKurus": 50_000},
        ).status_code
        == 422
    )

    # Geçersiz ay biçimi reddedilir (422).
    assert (
        client.post(
            "/butceler",
            headers=ayse_ust,
            json={"kategoriId": gider_id, "ay": "2026-1", "sinirKurus": 50_000},
        ).status_code
        == 422
    )
    assert client.get("/butceler?ay=2026-13", headers=ayse_ust).status_code == 422

    # Başarılı bütçe ve aynı kategori/ay için 409 tekrarı.
    ilk = client.post(
        "/butceler",
        headers=ayse_ust,
        json={"kategoriId": gider_id, "ay": "2026-12", "sinirKurus": 100_000},
    )
    assert ilk.status_code == 201
    butce_id = ilk.json()["id"]

    ikinci = client.post(
        "/butceler",
        headers=ayse_ust,
        json={"kategoriId": gider_id, "ay": "2026-12", "sinirKurus": 120_000},
    )
    assert ikinci.status_code == 409

    # Mehmet başkasının bütçesini güncelleyemez veya silemez (404).
    assert (
        client.put(
            f"/butceler/{butce_id}",
            headers=mehmet_ust,
            json={"sinirKurus": 90_000},
        ).status_code
        == 404
    )
    assert (
        client.delete(f"/butceler/{butce_id}", headers=mehmet_ust).status_code
        == 404
    )

    # Mehmet kendi adına aynı kategori ve ay için bütçe oluşturabilir.
    mehmet_butce = client.post(
        "/butceler",
        headers=mehmet_ust,
        json={"kategoriId": gider_id, "ay": "2026-12", "sinirKurus": 75_000},
    )
    assert mehmet_butce.status_code == 201


def test_e3_aylik_rapor_tek_sql_sum_group_by_ve_kullanici_izolasyonu(
    client, test_db_session_fabrikasi, kullanici_token, ikinci_kullanici_token
):
    ayse_ust = {"Authorization": f"Bearer {kullanici_token}"}
    mehmet_ust = {"Authorization": f"Bearer {ikinci_kullanici_token}"}

    ayse_hesap_id = client.get("/hesaplar", headers=ayse_ust).json()[0]["id"]
    mehmet_hesap_id = client.post(
        "/hesaplar",
        headers=mehmet_ust,
        json={"ad": "Mehmet Banka", "tur": "banka", "acilisKurus": 100_000},
    ).json()["id"]

    market_id = client.get("/kategoriler?tur=gider", headers=ayse_ust).json()[0][
        "id"
    ]
    ozel_kat_id = client.post(
        "/kategoriler",
        headers=ayse_ust,
        json={"ad": "Sinema", "tur": "gider"},
    ).json()["id"]

    client.post(
        "/islemler",
        headers=ayse_ust,
        json={
            "hesapId": ayse_hesap_id,
            "kategoriId": market_id,
            "tutarKurus": 60_000,
            "tarih": "2026-12-02",
            "aciklama": "Market 1",
        },
    )
    client.post(
        "/islemler",
        headers=ayse_ust,
        json={
            "hesapId": ayse_hesap_id,
            "kategoriId": market_id,
            "tutarKurus": 25_000,
            "tarih": "2026-12-10",
            "aciklama": "Market 2",
        },
    )
    client.post(
        "/islemler",
        headers=ayse_ust,
        json={
            "hesapId": ayse_hesap_id,
            "kategoriId": ozel_kat_id,
            "tutarKurus": 15_000,
            "tarih": "2026-12-11",
            "aciklama": "Bilet",
        },
    )
    # Mehmet'in aynı aydaki işlemi Ayşe'nin raporuna asla karışmamalı.
    client.post(
        "/islemler",
        headers=mehmet_ust,
        json={
            "hesapId": mehmet_hesap_id,
            "kategoriId": market_id,
            "tutarKurus": 900_000,
            "tarih": "2026-12-05",
            "aciklama": "Mehmet market",
        },
    )

    # Kişisel kategori arşivlenip 30 gün sonra silinse de raporda anlık adıyla görünür.
    client.delete(f"/kategoriler/{ozel_kat_id}", headers=ayse_ust)
    db = test_db_session_fabrikasi()
    try:
        suresi_dolan_arsivleri_temizle(
            db, simdi=datetime.now(timezone.utc) + timedelta(days=31)
        )
    finally:
        db.close()

    # Yürütülen SQL sorgularını say: rapor servisi tek SUM/GROUP BY sorgusu atmalı.
    yakalanan_sqller: list[str] = []

    def _sql_izle(_conn, _cursor, statement, _parameters, _context, _executemany):
        yakalanan_sqller.append(statement)

    # TestClient içindeki app engine/session bağlantısını dinlemek için get_db üzerinden
    # kullanılan motor dinlenemezse bile, doğrudan RaporServisi ile tek sorgu kanıtlanır.
    cevap = client.get("/raporlar/aylik-kategoriler?ay=2026-12", headers=ayse_ust)
    assert cevap.status_code == 200
    veri = cevap.json()
    assert veri["toplamGiderKurus"] == 100_000
    assert veri["toplamGelirKurus"] == 0
    etiketler = {k["kategoriAdi"]: k["toplamKurus"] for k in veri["kategoriler"]}
    assert etiketler == {
        "Market": 85_000,
        "Silinmiş kategori: Sinema": 15_000,
    }

    # Tek SQL sorgusu kanıtı:
    db2 = test_db_session_fabrikasi()
    try:
        from app.servisler.rapor_servisi import RaporServisi

        event.listen(db2.bind, "before_cursor_execute", _sql_izle)
        RaporServisi(db2, kullanici_id=2).aylik_kategori_toplamlari("2026-12")
        event.remove(db2.bind, "before_cursor_execute", _sql_izle)
        select_sayisi = [s for s in yakalanan_sqller if s.lstrip().upper().startswith("SELECT")]
        assert len(select_sayisi) == 1
        assert "SUM(" in select_sayisi[0].upper()
        assert "GROUP BY" in select_sayisi[0].upper()
    finally:
        db2.close()


def test_varsayilan_kategori_adi_degisince_anlik_ad_ve_aylik_rapor_tek_satir_olur(
    client, test_db_session_fabrikasi, kullanici_token, yonetici_token
):
    ayse_ust = {"Authorization": f"Bearer {kullanici_token}"}
    yonetici_ust = {"Authorization": f"Bearer {yonetici_token}"}

    hesap_id = client.get("/hesaplar", headers=ayse_ust).json()[0]["id"]
    varsayilan_kat = client.post(
        "/yonetim/kategoriler",
        headers=yonetici_ust,
        json={"ad": "Eski Market", "tur": "gider"},
    ).json()
    kat_id = varsayilan_kat["id"]

    ilk_islem = client.post(
        "/islemler",
        headers=ayse_ust,
        json={
            "hesapId": hesap_id,
            "kategoriId": kat_id,
            "tutarKurus": 30_000,
            "tarih": "2026-12-03",
            "aciklama": "Ilk alisveris",
        },
    )
    assert ilk_islem.status_code == 201
    ilk_islem_id = ilk_islem.json()["id"]

    guncelle = client.put(
        f"/yonetim/kategoriler/{kat_id}",
        headers=yonetici_ust,
        json={"ad": "Yeni Market", "tur": "gider"},
    )
    assert guncelle.status_code == 200

    db = test_db_session_fabrikasi()
    try:
        kayit = db.get(IslemDB, ilk_islem_id)
        assert kayit is not None
        assert kayit.kategori_adi_anlik == "Yeni Market"
    finally:
        db.close()

    ikinci_islem = client.post(
        "/islemler",
        headers=ayse_ust,
        json={
            "hesapId": hesap_id,
            "kategoriId": kat_id,
            "tutarKurus": 20_000,
            "tarih": "2026-12-12",
            "aciklama": "Ikinci alisveris",
        },
    )
    assert ikinci_islem.status_code == 201

    rapor = client.get("/raporlar/aylik-kategoriler?ay=2026-12", headers=ayse_ust)
    assert rapor.status_code == 200
    satirlar = [
        k for k in rapor.json()["kategoriler"] if k["kategoriId"] == kat_id
    ]
    assert len(satirlar) == 1
    assert satirlar[0]["kategoriAdi"] == "Yeni Market"
    assert satirlar[0]["toplamKurus"] == 50_000

    # Savunma katmanı: eski anlık ad kalsa bile kategori_id mevcutken rapor tek satır toplar.
    db2 = test_db_session_fabrikasi()
    try:
        kayit2 = db2.get(IslemDB, ilk_islem_id)
        assert kayit2 is not None
        kayit2.kategori_adi_anlik = "Eski Market"
        db2.commit()
    finally:
        db2.close()

    rapor2 = client.get("/raporlar/aylik-kategoriler?ay=2026-12", headers=ayse_ust)
    assert rapor2.status_code == 200
    satirlar2 = [
        k for k in rapor2.json()["kategoriler"] if k["kategoriId"] == kat_id
    ]
    assert len(satirlar2) == 1
    assert satirlar2[0]["kategoriAdi"] == "Yeni Market"
    assert satirlar2[0]["toplamKurus"] == 50_000


def test_arsivli_kisisel_ve_varsayilan_kategori_butcesi_silinemez_409(
    client, test_db_session_fabrikasi, kullanici_token, yonetici_token
):
    ayse_ust = {"Authorization": f"Bearer {kullanici_token}"}
    yonetici_ust = {"Authorization": f"Bearer {yonetici_token}"}

    # 1) Kişisel kategori: arşivliyken bütçe silinemez (409), geri yükleyince silinebilir.
    kisisel_kat = client.post(
        "/kategoriler",
        headers=ayse_ust,
        json={"ad": "Tatil", "tur": "gider"},
    )
    assert kisisel_kat.status_code == 201
    kisisel_kat_id = kisisel_kat.json()["id"]

    kisisel_butce = client.post(
        "/butceler",
        headers=ayse_ust,
        json={"kategoriId": kisisel_kat_id, "ay": "2026-12", "sinirKurus": 120_000},
    )
    assert kisisel_butce.status_code == 201
    kisisel_butce_id = kisisel_butce.json()["id"]

    assert (
        client.delete(f"/kategoriler/{kisisel_kat_id}", headers=ayse_ust).status_code
        == 200
    )

    sil_engelli = client.delete(f"/butceler/{kisisel_butce_id}", headers=ayse_ust)
    assert sil_engelli.status_code == 409

    butce_listesi = client.get("/butceler?ay=2026-12", headers=ayse_ust)
    assert butce_listesi.status_code == 200
    assert any(b["id"] == kisisel_butce_id for b in butce_listesi.json())

    assert (
        client.post(
            f"/kategoriler/{kisisel_kat_id}/geri-yukle", headers=ayse_ust
        ).status_code
        == 200
    )
    assert (
        client.delete(f"/butceler/{kisisel_butce_id}", headers=ayse_ust).status_code
        == 204
    )

    # 2) Süresi dolan kişisel kategori temizliği bağlı bütçeyi kalıcı silmeye devam eder.
    suresi_dolacak_kat_id = client.post(
        "/kategoriler",
        headers=ayse_ust,
        json={"ad": "Gecici Hobi", "tur": "gider"},
    ).json()["id"]
    suresi_dolacak_butce_id = client.post(
        "/butceler",
        headers=ayse_ust,
        json={
            "kategoriId": suresi_dolacak_kat_id,
            "ay": "2026-12",
            "sinirKurus": 40_000,
        },
    ).json()["id"]
    assert (
        client.delete(
            f"/kategoriler/{suresi_dolacak_kat_id}", headers=ayse_ust
        ).status_code
        == 200
    )

    db = test_db_session_fabrikasi()
    try:
        temizlik = suresi_dolan_arsivleri_temizle(
            db, simdi=datetime.now(timezone.utc) + timedelta(days=31)
        )
        assert temizlik["kategori"] == 1
        assert db.get(KategoriDB, suresi_dolacak_kat_id) is None
        assert db.get(ButceDB, suresi_dolacak_butce_id) is None
    finally:
        db.close()

    # 3) Varsayılan kategori: arşivliyken bütçe silinemez (409), yönetici geri yükleyince silinebilir.
    varsayilan_kat = client.post(
        "/yonetim/kategoriler",
        headers=yonetici_ust,
        json={"ad": "Ulasim Arac", "tur": "gider"},
    )
    assert varsayilan_kat.status_code == 201
    varsayilan_kat_id = varsayilan_kat.json()["id"]

    varsayilan_butce = client.post(
        "/butceler",
        headers=ayse_ust,
        json={"kategoriId": varsayilan_kat_id, "ay": "2026-12", "sinirKurus": 85_000},
    )
    assert varsayilan_butce.status_code == 201
    varsayilan_butce_id = varsayilan_butce.json()["id"]

    assert (
        client.delete(
            f"/yonetim/kategoriler/{varsayilan_kat_id}", headers=yonetici_ust
        ).status_code
        == 200
    )

    varsayilan_sil_engelli = client.delete(
        f"/butceler/{varsayilan_butce_id}", headers=ayse_ust
    )
    assert varsayilan_sil_engelli.status_code == 409

    liste_sonra = client.get("/butceler?ay=2026-12", headers=ayse_ust)
    assert liste_sonra.status_code == 200
    assert any(b["id"] == varsayilan_butce_id for b in liste_sonra.json())

    assert (
        client.post(
            f"/yonetim/kategoriler/{varsayilan_kat_id}/geri-yukle",
            headers=yonetici_ust,
        ).status_code
        == 200
    )
    assert (
        client.delete(
            f"/butceler/{varsayilan_butce_id}", headers=ayse_ust
        ).status_code
        == 204
    )
