"""Finans hesapları CRUD, bakiye/eksi bakiye, sahiplik (404) ve 30 gün arşiv testleri."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.orm_modeller import HesapDB, IslemDB, KategoriDB, KrediEkstresiDB
from app.servisler.arsiv_servisi import suresi_dolan_arsivleri_temizle
from app.servisler.hesap_servisi import HesapServisi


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


def test_hesap_crud_ve_kredi_limiti_dogrulamasi(client, kullanici_token):
    ust = {"Authorization": f"Bearer {kullanici_token}"}

    banka = client.post(
        "/hesaplar",
        headers=ust,
        json={
            "ad": "Vadesiz Banka",
            "tur": "banka",
            "acilisKurus": 500_000,
            "krediLimitiKurus": 999_999,  # Banka hesabında yok sayılmalı.
        },
    )
    assert banka.status_code == 201
    banka_veri = banka.json()
    assert banka_veri["guncelBakiyeKurus"] == 500_000
    assert banka_veri["krediLimitiKurus"] is None

    kredi = client.post(
        "/hesaplar",
        headers=ust,
        json={
            "ad": "Axess",
            "tur": "kredi",
            "acilisKurus": 100_000,
            "krediLimitiKurus": 1_000_000,
        },
    )
    assert kredi.status_code == 201
    kredi_veri = kredi.json()
    assert kredi_veri["borcKurus"] == 100_000
    assert kredi_veri["guncelBakiyeKurus"] == -100_000
    assert kredi_veri["krediKullanimYuzdesi"] == 10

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


def test_bakiye_eksi_bakiye_borcu_ve_ozet_ayrimi(
    client, test_db_session_fabrikasi, tohum_kullanicilar, kullanici_token
):
    _, ayse, _ = tohum_kullanicilar
    ust = {"Authorization": f"Bearer {kullanici_token}"}

    # Ayse'nin tohumdaki 'Cuzdan' hesabı 100_000 kuruş (1000 TL) açılış bakiyeli.
    hesaplar = client.get("/hesaplar", headers=ust).json()
    cuzdan_id = hesaplar[0]["id"]

    kredi_cevap = client.post(
        "/hesaplar",
        headers=ust,
        json={
            "ad": "Maximum",
            "tur": "kredi",
            "acilisKurus": 0,
            "krediLimitiKurus": 2_000_000,
        },
    )
    kredi_id = kredi_cevap.json()["id"]

    db = test_db_session_fabrikasi()
    try:
        kat = db.execute(select(KategoriDB)).scalar_one()
        simdi_str = _simdi().isoformat()
        # Nakit hesaptan açılış bakiyesini (100_000) aşan 160_000 kuruş gider -> -60_000 eksi bakiye.
        db.add(
            IslemDB(
                kullanici_id=ayse.id,
                hesap_id=cuzdan_id,
                kategori_id=kat.id,
                tur="gider",
                kaynak="elle",
                tutar_kurus=160_000,
                tarih="2026-12-05",
                aciklama="Acil odeme",
                olusturma_zamani=simdi_str,
            )
        )
        # Kredi kartından 300_000 gider + 50_000 faiz, sonra banka dışı 100_000 kredi ödemesi -> borç 250_000.
        db.add(
            IslemDB(
                kullanici_id=ayse.id,
                hesap_id=kredi_id,
                kategori_id=kat.id,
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
                kategori_id=kat.id,
                tur="kredi_faizi",
                kaynak="kredi_faiz",
                tutar_kurus=50_000,
                tarih="2026-12-07",
                aciklama="Donem faizi",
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
                aciklama="Kart odemesi",
                olusturma_zamani=simdi_str,
            )
        )
        db.commit()
    finally:
        db.close()

    cuzdan_detay = client.get(f"/hesaplar/{cuzdan_id}", headers=ust).json()
    # 100_000 - 160_000 - 100_000 = -160_000 kuruş (borç olarak gösterilir).
    assert cuzdan_detay["guncelBakiyeKurus"] == -160_000
    assert cuzdan_detay["borcKurus"] == 160_000
    assert cuzdan_detay["eksiBakiyeMi"] is True

    kredi_detay = client.get(f"/hesaplar/{kredi_id}", headers=ust).json()
    assert kredi_detay["borcKurus"] == 250_000
    assert kredi_detay["guncelBakiyeKurus"] == -250_000
    assert kredi_detay["krediKullanimYuzdesi"] == 12

    ozet = client.get("/hesaplar/ozet", headers=ust).json()
    assert ozet["nakitBankaToplamKurus"] == -160_000
    assert ozet["eksiBakiyeBorcKurus"] == 160_000
    assert ozet["krediBorcuKurus"] == 250_000
    assert ozet["netBakiyeKurus"] == -410_000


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
        client.delete(
            f"/hesaplar/{ayse_hesap_id}", headers=mehmet_ust
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/hesaplar/{ayse_hesap_id}/geri-yukle", headers=mehmet_ust
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/hesaplar/{ayse_hesap_id}/islemler", headers=mehmet_ust
        ).status_code
        == 404
    )


def test_arsivleme_yeni_islem_engeli_gecmis_gorunumu_ve_geri_yukleme(
    client, test_db_session_fabrikasi, tohum_kullanicilar, kullanici_token
):
    _, ayse, _ = tohum_kullanicilar
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    hesap_id = client.get("/hesaplar", headers=ust).json()[0]["id"]

    db = test_db_session_fabrikasi()
    try:
        kat = db.execute(select(KategoriDB)).scalar_one()
        db.add(
            IslemDB(
                kullanici_id=ayse.id,
                hesap_id=hesap_id,
                kategori_id=kat.id,
                tur="gider",
                kaynak="elle",
                tutar_kurus=25_000,
                tarih="2026-12-01",
                aciklama="Eski market fis",
                olusturma_zamani=_simdi().isoformat(),
            )
        )
        db.commit()
    finally:
        db.close()

    arsiv = client.delete(f"/hesaplar/{hesap_id}", headers=ust)
    assert arsiv.status_code == 200
    assert arsiv.json()["arsivlendiMi"] is True
    assert arsiv.json()["kaliciSilmeZamani"] is not None

    # Aktif listede görünmez, arşiv listesinde görünür.
    assert client.get("/hesaplar?durum=aktif", headers=ust).json() == []
    assert len(client.get("/hesaplar?durum=arsiv", headers=ust).json()) == 1

    # Arşivli hesap düzenlenemez (409) ve yeni işlem kapısı 409 fırlatır.
    assert (
        client.put(
            f"/hesaplar/{hesap_id}",
            headers=ust,
            json={"ad": "Yeni Ad", "acilisKurus": 0},
        ).status_code
        == 409
    )
    db = test_db_session_fabrikasi()
    try:
        with pytest.raises(HTTPException) as exc_info:
            HesapServisi(db, ayse.id).aktif_hesap_dogrula(hesap_id)
        assert exc_info.value.status_code == 409
    finally:
        db.close()

    # Arşivliyken geçmiş işlemler okunmaya devam eder.
    gecmis = client.get(f"/hesaplar/{hesap_id}/islemler", headers=ust)
    assert gecmis.status_code == 200
    assert len(gecmis.json()) == 1
    assert gecmis.json()[0]["aciklama"] == "Eski market fis"

    # 30 gün içinde geri yüklenebilir.
    geri = client.post(f"/hesaplar/{hesap_id}/geri-yukle", headers=ust)
    assert geri.status_code == 200
    assert geri.json()["arsivlendiMi"] is False
    assert len(client.get("/hesaplar?durum=aktif", headers=ust).json()) == 1


def test_tur_bazli_ve_tum_hesaplar_toplu_arsivleme(client, kullanici_token):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    client.post(
        "/hesaplar",
        headers=ust,
        json={"ad": "Banka 1", "tur": "banka", "acilisKurus": 10_000},
    )
    client.post(
        "/hesaplar",
        headers=ust,
        json={"ad": "Banka 2", "tur": "banka", "acilisKurus": 20_000},
    )

    banka_arsiv = client.post(
        "/hesaplar/toplu-arsivle",
        headers=ust,
        json={"tur": "banka"},
    )
    assert banka_arsiv.status_code == 200
    assert banka_arsiv.json()["arsivlenenAdet"] == 2

    kalan_aktif = client.get("/hesaplar?durum=aktif", headers=ust).json()
    assert len(kalan_aktif) == 1
    assert kalan_aktif[0]["tur"] == "nakit"

    tumunu_arsivle = client.post(
        "/hesaplar/toplu-arsivle",
        headers=ust,
        json={"tur": None},
    )
    assert tumunu_arsivle.status_code == 200
    assert tumunu_arsivle.json()["arsivlenenAdet"] == 1
    assert client.get("/hesaplar?durum=aktif", headers=ust).json() == []


def test_otuz_gun_sonunda_arsiv_ve_iliskili_veriler_kalici_silinir(
    test_db_session_fabrikasi, tohum_kullanicilar
):
    _, ayse, mehmet = tohum_kullanicilar
    baslangic = _simdi()

    db = test_db_session_fabrikasi()
    try:
        kat = db.execute(select(KategoriDB)).scalar_one()
        ayse_servis = HesapServisi(db, ayse.id)
        mehmet_servis = HesapServisi(db, mehmet.id)

        kredi = ayse_servis.olustur(
            type(
                "Girdi",
                (),
                {
                    "ad": "Silinecek Kart",
                    "tur": "kredi",
                    "acilis_kurus": 0,
                    "kredi_limiti_kurus": 500_000,
                },
            )()
        )
        mehmet_hesap = mehmet_servis.olustur(
            type(
                "Girdi",
                (),
                {
                    "ad": "Mehmet Nakit",
                    "tur": "nakit",
                    "acilis_kurus": 50_000,
                    "kredi_limiti_kurus": None,
                },
            )()
        )

        db.add(
            IslemDB(
                kullanici_id=ayse.id,
                hesap_id=kredi.id,
                kategori_id=kat.id,
                tur="gider",
                kaynak="elle",
                tutar_kurus=30_000,
                tarih="2026-12-08",
                aciklama="Bagli islem",
                olusturma_zamani=baslangic.isoformat(),
            )
        )
        db.add(
            KrediEkstresiDB(
                kullanici_id=ayse.id,
                kredi_hesap_id=kredi.id,
                donem="2026-12",
                ekstre_borcu_kurus=30_000,
                asgari_odeme_kurus=10_000,
                son_odeme_tarihi="2026-12-20",
                aylik_faiz_orani_bp=300,
                olusturma_zamani=baslangic.isoformat(),
            )
        )
        db.commit()

        ayse_servis.arsivle(kredi.id, simdi=baslangic)

        # 29. günde henüz silinmez.
        yirmi_dokuz = suresi_dolan_arsivleri_temizle(
            db, ayse.id, simdi=baslangic + timedelta(days=29)
        )
        assert yirmi_dokuz["hesap"] == 0
        assert db.get(HesapDB, kredi.id) is not None

        # 30 gün dolduktan sonra hesap ve bağlı tüm kayıtlar kalıcı silinir.
        otuz_bir = suresi_dolan_arsivleri_temizle(
            db, ayse.id, simdi=baslangic + timedelta(days=31)
        )
        assert otuz_bir["hesap"] == 1
        assert db.get(HesapDB, kredi.id) is None
        assert (
            db.execute(
                select(IslemDB).where(IslemDB.hesap_id == kredi.id)
            ).scalars().all()
            == []
        )
        assert (
            db.execute(
                select(KrediEkstresiDB).where(
                    KrediEkstresiDB.kredi_hesap_id == kredi.id
                )
            ).scalars().all()
            == []
        )
        # Mehmet'in hesabı etkilenmez.
        assert db.get(HesapDB, mehmet_hesap.id) is not None
    finally:
        db.close()
