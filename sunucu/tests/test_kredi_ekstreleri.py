"""Kredi kartı ekstresi, asgari/tam/özel ödeme, bakiye engeli, devir faizi ve tekillik testleri."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import threading

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from app.guvenlik import sifre_ozetle
from app.modeller import KrediOdemeGirdi
from app.orm_modeller import (
    HesapDB,
    IslemDB,
    KategoriDB,
    KrediEkstresiDB,
    KullaniciDB,
    TekrarlayanIslemDB,
)
from app.servisler.arsiv_servisi import suresi_dolan_arsivleri_temizle
from app.servisler.islem_servisi import IslemServisi
from app.servisler.kredi_servisi import KrediServisi, _faiz_kurus_hesapla
from app.veritabani import Base, sqlite_baglanti_ayarla


def _kredi_ve_banka_kur(
    client, ust: dict[str, str], *, kredi_acilis_kurus: int = 0
):
    banka = client.post(
        "/hesaplar",
        headers=ust,
        json={"ad": "Vadesiz Banka", "tur": "banka", "acilisKurus": 1_500_000},
    )
    assert banka.status_code == 201
    kredi = client.post(
        "/hesaplar",
        headers=ust,
        json={
            "ad": "Bonus Kart",
            "tur": "kredi",
            "acilisKurus": kredi_acilis_kurus,
            "krediLimitiKurus": 2_000_000,
        },
    )
    assert kredi.status_code == 201
    return banka.json(), kredi.json()


def test_kredi_ekstreleri_yetki_ve_sahiplik_404(
    client, kullanici_token, ikinci_kullanici_token, yonetici_token
):
    assert client.get("/kredi-ekstreleri").status_code == 401
    assert (
        client.get(
            "/kredi-ekstreleri",
            headers={"Authorization": f"Bearer {yonetici_token}"},
        ).status_code
        == 403
    )

    ayse_ust = {"Authorization": f"Bearer {kullanici_token}"}
    mehmet_ust = {"Authorization": f"Bearer {ikinci_kullanici_token}"}

    banka, kredi = _kredi_ve_banka_kur(client, ayse_ust, kredi_acilis_kurus=300_000)
    ekstre = client.post(
        "/kredi-ekstreleri",
        headers=ayse_ust,
        json={
            "krediHesapId": kredi["id"],
            "donem": "2026-11",
            "ekstreBorcuKurus": 300_000,
            "asgariOdemeKurus": 60_000,
            "sonOdemeTarihi": "2026-11-25",
            "aylikFaizOraniBp": 300,
        },
    )
    assert ekstre.status_code == 201
    ekstre_id = ekstre.json()["id"]

    # Mehmet Ayşe'nin kartına/ekstresine dokunamaz -> 404.
    assert (
        client.get(
            f"/kredi-ekstreleri?kredi_hesap_id={kredi['id']}", headers=mehmet_ust
        ).status_code
        == 404
    )
    assert (
        client.get(f"/kredi-ekstreleri/{ekstre_id}", headers=mehmet_ust).status_code
        == 404
    )
    assert (
        client.post(
            f"/kredi-ekstreleri/{ekstre_id}/faiz-uygula", headers=mehmet_ust
        ).status_code
        == 404
    )

    mehmet_banka = client.post(
        "/hesaplar",
        headers=mehmet_ust,
        json={"ad": "Mehmet Banka", "tur": "banka", "acilisKurus": 500_000},
    ).json()
    assert (
        client.post(
            f"/kredi-ekstreleri/{ekstre_id}/odeme",
            headers=mehmet_ust,
            json={
                "odemeHesapId": mehmet_banka["id"],
                "odemeTipi": "tam",
                "tarih": "2026-11-20",
            },
        ).status_code
        == 404
    )
    # Ayşe de Mehmet'in banka hesabından ödeme yapamaz -> 404.
    assert (
        client.post(
            f"/kredi-ekstreleri/{ekstre_id}/odeme",
            headers=ayse_ust,
            json={
                "odemeHesapId": mehmet_banka["id"],
                "odemeTipi": "tam",
                "tarih": "2026-11-20",
            },
        ).status_code
        == 404
    )
    assert banka["id"] > 0


def test_ekstre_olusturma_guncelleme_ve_dogrulama_kurallari(client, kullanici_token):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    banka, kredi = _kredi_ve_banka_kur(client, ust, kredi_acilis_kurus=250_000)

    # Kredi olmayan hesaba ekstre açılmaz (422).
    assert (
        client.post(
            "/kredi-ekstreleri",
            headers=ust,
            json={
                "krediHesapId": banka["id"],
                "donem": "2026-11",
                "ekstreBorcuKurus": 100_000,
                "asgariOdemeKurus": 20_000,
                "sonOdemeTarihi": "2026-11-25",
                "aylikFaizOraniBp": 300,
            },
        ).status_code
        == 422
    )

    # Asgari ödeme > ekstre borcu reddedilir (422).
    assert (
        client.post(
            "/kredi-ekstreleri",
            headers=ust,
            json={
                "krediHesapId": kredi["id"],
                "donem": "2026-11",
                "ekstreBorcuKurus": 100_000,
                "asgariOdemeKurus": 120_000,
                "sonOdemeTarihi": "2026-11-25",
                "aylikFaizOraniBp": 300,
            },
        ).status_code
        == 422
    )

    ilk = client.post(
        "/kredi-ekstreleri",
        headers=ust,
        json={
            "krediHesapId": kredi["id"],
            "donem": "2026-11",
            "ekstreBorcuKurus": 200_000,
            "asgariOdemeKurus": 40_000,
            "sonOdemeTarihi": "2026-11-25",
            "aylikFaizOraniBp": 300,
        },
    )
    assert ilk.status_code == 201
    ekstre_id = ilk.json()["id"]

    # Aynı kart ve dönem ikinci kez oluşturulamaz (409).
    assert (
        client.post(
            "/kredi-ekstreleri",
            headers=ust,
            json={
                "krediHesapId": kredi["id"],
                "donem": "2026-11",
                "ekstreBorcuKurus": 250_000,
                "asgariOdemeKurus": 50_000,
                "sonOdemeTarihi": "2026-11-25",
                "aylikFaizOraniBp": 300,
            },
        ).status_code
        == 409
    )

    guncelle = client.put(
        f"/kredi-ekstreleri/{ekstre_id}",
        headers=ust,
        json={
            "ekstreBorcuKurus": 250_000,
            "asgariOdemeKurus": 50_000,
            "sonOdemeTarihi": "2026-11-26",
            "aylikFaizOraniBp": 350,
        },
    )
    assert guncelle.status_code == 200
    assert guncelle.json()["ekstreBorcuKurus"] == 250_000
    assert guncelle.json()["aylikFaizOraniBp"] == 350

    # Arşivli kredi kartına ekstre eklenemez (409).
    assert client.delete(f"/hesaplar/{kredi['id']}", headers=ust).status_code == 200
    assert (
        client.post(
            "/kredi-ekstreleri",
            headers=ust,
            json={
                "krediHesapId": kredi["id"],
                "donem": "2026-12",
                "ekstreBorcuKurus": 100_000,
                "asgariOdemeKurus": 20_000,
                "sonOdemeTarihi": "2026-12-25",
                "aylikFaizOraniBp": 300,
            },
        ).status_code
        == 409
    )


def test_odeme_secenekleri_ozel_sinir_yetersiz_bakiye_ve_asgari_alti_uyari(
    client, kullanici_token
):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    banka, kredi = _kredi_ve_banka_kur(client, ust)
    # İlk kurulum nakit hesabı (100_000 kr = 1.000,00 TL) al.
    hesaplar = client.get("/hesaplar", headers=ust).json()
    nakit = next(h for h in hesaplar if h["tur"] == "nakit")

    gider_kat_id = client.get("/kategoriler?tur=gider", headers=ust).json()[0]["id"]
    # Kredi kartıyla 600_000 kr (6.000,00 TL) harcama yap.
    assert (
        client.post(
            "/islemler",
            headers=ust,
            json={
                "hesapId": kredi["id"],
                "kategoriId": gider_kat_id,
                "tutarKurus": 600_000,
                "tarih": "2026-11-10",
                "aciklama": "Elektronik",
            },
        ).status_code
        == 201
    )

    ekstre = client.post(
        "/kredi-ekstreleri",
        headers=ust,
        json={
            "krediHesapId": kredi["id"],
            "donem": "2026-11",
            "ekstreBorcuKurus": 500_000,
            "asgariOdemeKurus": 150_000,
            "sonOdemeTarihi": "2026-11-25",
            "aylikFaizOraniBp": 300,
        },
    ).json()
    ekstre_id = ekstre["id"]

    # Kredi kartından kredi ödemesi yapılamaz (422).
    assert (
        client.post(
            f"/kredi-ekstreleri/{ekstre_id}/odeme",
            headers=ust,
            json={
                "odemeHesapId": kredi["id"],
                "odemeTipi": "asgari",
                "tarih": "2026-11-18",
            },
        ).status_code
        == 422
    )

    # Karar 3: Özel ödeme kalan ekstre borcunu (500_000) aşamaz -> 422 (kart borcu 600_000 olsa bile).
    assert (
        client.post(
            f"/kredi-ekstreleri/{ekstre_id}/odeme",
            headers=ust,
            json={
                "odemeHesapId": banka["id"],
                "odemeTipi": "ozel",
                "tutarKurus": 550_000,
                "tarih": "2026-11-18",
            },
        ).status_code
        == 422
    )

    # Yetersiz bakiye (nakit = 100_000, asgari = 150_000) -> 409, bakiye ve borç değişmez.
    yetersiz = client.post(
        f"/kredi-ekstreleri/{ekstre_id}/odeme",
        headers=ust,
        json={
            "odemeHesapId": nakit["id"],
            "odemeTipi": "asgari",
            "tarih": "2026-11-18",
        },
    )
    assert yetersiz.status_code == 409
    assert "borcunuz devam ediyor" in yetersiz.json()["detail"].lower()
    assert (
        client.get(f"/hesaplar/{nakit['id']}", headers=ust).json()["guncelBakiyeKurus"]
        == 100_000
    )
    assert client.get(f"/hesaplar/{kredi['id']}", headers=ust).json()["borcKurus"] == 600_000

    # Asgariden az özel ödeme (100_000 < 150_000) -> 201 + asgariAltiUyari=True.
    asgari_alti = client.post(
        f"/kredi-ekstreleri/{ekstre_id}/odeme",
        headers=ust,
        json={
            "odemeHesapId": nakit["id"],
            "odemeTipi": "ozel",
            "tutarKurus": 100_000,
            "tarih": "2026-11-19",
            "aciklama": "Nakit kismi odeme",
        },
    )
    assert asgari_alti.status_code == 201
    veri1 = asgari_alti.json()
    assert veri1["asgariAltiUyari"] is True
    assert veri1["uyariMesaji"] is not None
    assert veri1["odemeHesapGuncelBakiyeKurus"] == 0
    assert veri1["krediKartGuncelBorcKurus"] == 500_000

    # Ödenmiş tutarın (100_000) altına ekstre borcu çekilemez -> 409.
    assert (
        client.put(
            f"/kredi-ekstreleri/{ekstre_id}",
            headers=ust,
            json={
                "ekstreBorcuKurus": 80_000,
                "asgariOdemeKurus": 40_000,
                "sonOdemeTarihi": "2026-11-25",
                "aylikFaizOraniBp": 300,
            },
        ).status_code
        == 409
    )

    # Kalan asgari ödeme (50_000) banka hesabından tamamlanınca uyarı kalkar (asgariAltiUyari=False).
    kalan_asgari = client.post(
        f"/kredi-ekstreleri/{ekstre_id}/odeme",
        headers=ust,
        json={
            "odemeHesapId": banka["id"],
            "odemeTipi": "asgari",
            "tarih": "2026-11-20",
        },
    )
    assert kalan_asgari.status_code == 201
    veri2 = kalan_asgari.json()
    assert veri2["odenenTutarKurus"] == 50_000
    assert veri2["asgariAltiUyari"] is False
    assert veri2["ekstre"]["asgariTamamlandiMi"] is True
    assert veri2["ekstre"]["kalanEkstreBorcuKurus"] == 350_000

    # Kalan ekstre borcu (350_000) tam ödeme ile kapatılır.
    tam = client.post(
        f"/kredi-ekstreleri/{ekstre_id}/odeme",
        headers=ust,
        json={
            "odemeHesapId": banka["id"],
            "odemeTipi": "tam",
            "tarih": "2026-11-21",
        },
    )
    assert tam.status_code == 201
    assert tam.json()["odenenTutarKurus"] == 350_000
    assert tam.json()["ekstre"]["tamamenOdendiMi"] is True
    assert tam.json()["odemeHesapGuncelBakiyeKurus"] == 1_100_000
    assert tam.json()["krediKartGuncelBorcKurus"] == 100_000


def test_devir_faizi_tarih_oran_ve_mukerrer_engelleri(
    client, test_db_session_fabrikasi, kullanici_token
):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    banka, kredi = _kredi_ve_banka_kur(client, ust)
    gider_kat_id = client.get("/kategoriler?tur=gider", headers=ust).json()[0]["id"]

    # 333,33 TL ekstre + yuvarlama testi (%3,75 -> 375 bp -> 33_333 * 375 / 10_000 = 1249.9875 -> 1250 kr)
    assert (
        client.post(
            "/islemler",
            headers=ust,
            json={
                "hesapId": kredi["id"],
                "kategoriId": gider_kat_id,
                "tutarKurus": 1_000_000,
                "tarih": "2026-11-05",
                "aciklama": "Kart harcama",
            },
        ).status_code
        == 201
    )

    ekstre_kasim = client.post(
        "/kredi-ekstreleri",
        headers=ust,
        json={
            "krediHesapId": kredi["id"],
            "donem": "2026-11",
            "ekstreBorcuKurus": 1_000_000,
            "asgariOdemeKurus": 200_000,
            "sonOdemeTarihi": "2026-11-25",
            "aylikFaizOraniBp": 300,
        },
    ).json()
    kasim_id = ekstre_kasim["id"]

    # 400_000 kr öde -> kalan = 600_000 kr.
    assert (
        client.post(
            f"/kredi-ekstreleri/{kasim_id}/odeme",
            headers=ust,
            json={
                "odemeHesapId": banka["id"],
                "odemeTipi": "ozel",
                "tutarKurus": 400_000,
                "tarih": "2026-11-22",
            },
        ).status_code
        == 201
    )

    # Yeni dönem (2026-12) ekstresi 500 bp ile eklenince 2026-11 kendi oranı (%3,00 = 300 bp) ile devreder.
    aralik = client.post(
        "/kredi-ekstreleri",
        headers=ust,
        json={
            "krediHesapId": kredi["id"],
            "donem": "2026-12",
            "ekstreBorcuKurus": 618_000,
            "asgariOdemeKurus": 120_000,
            "sonOdemeTarihi": "2026-12-25",
            "aylikFaizOraniBp": 0,
        },
    )
    assert aralik.status_code == 201
    aralik_id = aralik.json()["id"]

    kasim_detay = client.get(f"/kredi-ekstreleri/{kasim_id}", headers=ust).json()
    assert kasim_detay["ekstre"]["faizUygulandiMi"] is True
    assert kasim_detay["ekstre"]["uygulananFaizKurus"] == 18_000
    assert kasim_detay["ekstre"]["devredenBorcKurus"] == 618_000

    faiz_hareketleri = [
        h for h in kasim_detay["hareketler"] if h["tur"] == "kredi_faizi"
    ]
    assert len(faiz_hareketleri) == 1
    assert faiz_hareketleri[0]["tarih"] == "2026-12-01"
    assert faiz_hareketleri[0]["tutarKurus"] == 18_000

    # Karar 4: Devretmiş ekstrenin borç/asgari/faiz oranı değiştirilemez (409); yalnız son ödeme tarihi değişir.
    assert (
        client.put(
            f"/kredi-ekstreleri/{kasim_id}",
            headers=ust,
            json={
                "ekstreBorcuKurus": 950_000,
                "asgariOdemeKurus": 200_000,
                "sonOdemeTarihi": "2026-11-25",
                "aylikFaizOraniBp": 300,
            },
        ).status_code
        == 409
    )
    assert (
        client.put(
            f"/kredi-ekstreleri/{kasim_id}",
            headers=ust,
            json={
                "ekstreBorcuKurus": 1_000_000,
                "asgariOdemeKurus": 200_000,
                "sonOdemeTarihi": "2026-11-28",
                "aylikFaizOraniBp": 300,
            },
        ).status_code
        == 200
    )

    # Karar 5: Devretmiş eski ekstreye yeni ödeme yapılamaz (409) ve ikinci kez faiz uygulanamaz (409).
    assert (
        client.post(
            f"/kredi-ekstreleri/{kasim_id}/odeme",
            headers=ust,
            json={
                "odemeHesapId": banka["id"],
                "odemeTipi": "tam",
                "tarih": "2026-12-02",
            },
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/kredi-ekstreleri/{kasim_id}/faiz-uygula", headers=ust
        ).status_code
        == 409
    )

    # Kredi ödeme/faiz işlemleri DELETE /islemler/{id} ile silinemez (409).
    assert (
        client.delete(f"/islemler/{faiz_hareketleri[0]['id']}", headers=ust).status_code
        == 409
    )

    # Veritabanı düzeyinde kısmi benzersiz indeks ikinci faiz satırını engeller.
    db = test_db_session_fabrikasi()
    try:
        db.add(
            IslemDB(
                kullanici_id=2,
                hesap_id=kredi["id"],
                kredi_ekstre_id=kasim_id,
                tur="kredi_faizi",
                kaynak="kredi_faiz",
                tutar_kurus=1_000,
                tarih="2026-12-01",
                aciklama="Cift faiz denemesi",
                olusturma_zamani=datetime.now(timezone.utc).isoformat(),
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
    finally:
        db.close()

    # Karar 2: Oranı %0 olan 2026-12 ekstresine 2027-01 açılırken yeni dönemin oranı uygulanmaz (%0 -> 0 faiz).
    ocak = client.post(
        "/kredi-ekstreleri",
        headers=ust,
        json={
            "krediHesapId": kredi["id"],
            "donem": "2027-01",
            "ekstreBorcuKurus": 618_000,
            "asgariOdemeKurus": 120_000,
            "sonOdemeTarihi": "2027-01-25",
            "aylikFaizOraniBp": 450,
        },
    )
    assert ocak.status_code == 201
    aralik_son = client.get(f"/kredi-ekstreleri/{aralik_id}", headers=ust).json()
    assert aralik_son["ekstre"]["faizUygulandiMi"] is True
    assert aralik_son["ekstre"]["uygulananFaizKurus"] == 0
    assert aralik_son["ekstre"]["devredenBorcKurus"] == 618_000
    assert aralik_son["hareketler"] == []


def test_aylik_raporda_kredi_odemesi_cift_sayilmaz_faiz_ayri_kalem_olur(
    client, kullanici_token
):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    banka, kredi = _kredi_ve_banka_kur(client, ust)
    gider_kat_id = client.get("/kategoriler?tur=gider", headers=ust).json()[0]["id"]

    # Kasım ayında 200_000 kr kart harcaması (2.000,00 TL).
    assert (
        client.post(
            "/islemler",
            headers=ust,
            json={
                "hesapId": kredi["id"],
                "kategoriId": gider_kat_id,
                "tutarKurus": 200_000,
                "tarih": "2026-11-10",
                "aciklama": "Market",
            },
        ).status_code
        == 201
    )

    ekstre = client.post(
        "/kredi-ekstreleri",
        headers=ust,
        json={
            "krediHesapId": kredi["id"],
            "donem": "2026-11",
            "ekstreBorcuKurus": 200_000,
            "asgariOdemeKurus": 40_000,
            "sonOdemeTarihi": "2026-11-25",
            "aylikFaizOraniBp": 300,
        },
    ).json()

    # Kasım'da 100_000 kr ödeme -> gidere eklenmemeli; kalan 100_000 kr.
    assert (
        client.post(
            f"/kredi-ekstreleri/{ekstre['id']}/odeme",
            headers=ust,
            json={
                "odemeHesapId": banka["id"],
                "odemeTipi": "ozel",
                "tutarKurus": 100_000,
                "tarih": "2026-11-20",
            },
        ).status_code
        == 201
    )

    # Açık devir: kalan 100_000 * 300 bp = 3_000 kr (30,00 TL), tarih: 2026-12-01.
    faiz_yanit = client.post(
        f"/kredi-ekstreleri/{ekstre['id']}/faiz-uygula", headers=ust
    )
    assert faiz_yanit.status_code == 200
    assert faiz_yanit.json()["uygulananFaizKurus"] == 3_000

    # Kasım raporu: yalnız 200_000 kr Market gideri; 100_000 kr kredi ödemesi sayılmaz.
    kasim_raporu = client.get("/raporlar/aylik-kategoriler?ay=2026-11", headers=ust).json()
    assert kasim_raporu["toplamGiderKurus"] == 200_000
    assert kasim_raporu["kategoriler"][0]["toplamKurus"] == 200_000

    # Aralık raporu: devir faizi 2026-12-01 tarihli olduğu için ayrı "Kredi Faizi" kalemi olarak görünür.
    aralik_raporu = client.get("/raporlar/aylik-kategoriler?ay=2026-12", headers=ust).json()
    assert aralik_raporu["toplamGiderKurus"] == 3_000
    assert aralik_raporu["kategoriler"] == [
        {
            "kategoriId": None,
            "kategoriAdi": "Kredi Faizi",
            "kategoriSilindiMi": False,
            "kategoriArsivliMi": False,
            "tur": "kredi_faizi",
            "toplamKurus": 3_000,
        }
    ]


def test_eszamanli_kredi_odemesi_fazla_odemeye_yol_acmaz(tmp_path):
    """Gerçek SQLite dosyası ve BEGIN IMMEDIATE ile eşzamanlı iki tam ödeme yarışını test eder."""
    db_yolu = tmp_path / "es_zamanli_kredi.db"
    dosya_engine = create_engine(f"sqlite:///{db_yolu}", poolclass=NullPool)
    sqlite_baglanti_ayarla(dosya_engine)
    Base.metadata.create_all(dosya_engine)
    SessionFabrikasi = sessionmaker(bind=dosya_engine)

    simdi = datetime.now(timezone.utc).isoformat()
    db = SessionFabrikasi()
    try:
        kullanici = KullaniciDB(
            kullanici_adi="yarisma_ayse",
            ad="Ayse",
            soyad="Test",
            sifre_ozeti=sifre_ozetle("ayse1234"),
            rol="kullanici",
            olusturma_zamani=simdi,
            guncelleme_zamani=simdi,
        )
        db.add(kullanici)
        db.flush()

        banka = HesapDB(
            kullanici_id=kullanici.id,
            ad="Banka",
            tur="banka",
            acilis_kurus=1_000_000,
            olusturma_zamani=simdi,
        )
        kredi = HesapDB(
            kullanici_id=kullanici.id,
            ad="Kart",
            tur="kredi",
            acilis_kurus=300_000,
            kredi_limiti_kurus=500_000,
            olusturma_zamani=simdi,
        )
        db.add_all([banka, kredi])
        db.flush()

        ekstre = KrediEkstresiDB(
            kullanici_id=kullanici.id,
            kredi_hesap_id=kredi.id,
            donem="2026-12",
            ekstre_borcu_kurus=300_000,
            asgari_odeme_kurus=60_000,
            son_odeme_tarihi="2026-12-25",
            aylik_faiz_orani_bp=300,
            olusturma_zamani=simdi,
        )
        db.add(ekstre)
        db.commit()

        kullanici_id = kullanici.id
        banka_id = banka.id
        ekstre_id = ekstre.id
    finally:
        db.close()

    bariyer = threading.Barrier(2)

    def _tam_odeme_calistir() -> tuple[str, int]:
        oturum = SessionFabrikasi()
        try:
            bariyer.wait(timeout=5)
            sonuc = KrediServisi(oturum, kullanici_id).odeme_yap(
                ekstre_id,
                KrediOdemeGirdi(
                    odeme_hesap_id=banka_id,
                    odeme_tipi="tam",
                    tarih="2026-12-20",
                    aciklama="Eszamanli odeme",
                ),
            )
            return ("ok", sonuc.odenen_tutar_kurus)
        except HTTPException as exc:
            oturum.rollback()
            return ("hata", exc.status_code)
        finally:
            oturum.close()

    try:
        with ThreadPoolExecutor(max_workers=2) as havuz:
            gelecekler = [
                havuz.submit(_tam_odeme_calistir),
                havuz.submit(_tam_odeme_calistir),
            ]
            sonuclar = [g.result(timeout=10) for g in gelecekler]

        basarililar = [s for s in sonuclar if s[0] == "ok"]
        reddedilenler = [s for s in sonuclar if s[0] == "hata"]
        assert len(basarililar) == 1
        assert basarililar[0][1] == 300_000
        assert len(reddedilenler) == 1
        assert reddedilenler[0][1] == 409

        assert _faiz_kurus_hesapla(33_333, 375) == 1_250
        assert _faiz_kurus_hesapla(0, 375) == 0
        assert _faiz_kurus_hesapla(50_000, 0) == 0

        kontrol = SessionFabrikasi()
        try:
            ekstre_son = kontrol.get(KrediEkstresiDB, ekstre_id)
            assert ekstre_son is not None
            assert ekstre_son.odenen_kurus == 300_000
            odemeler = (
                kontrol.execute(
                    select(IslemDB).where(IslemDB.kredi_ekstre_id == ekstre_id)
                )
                .scalars()
                .all()
            )
            assert len(odemeler) == 1
        finally:
            kontrol.close()
    finally:
        dosya_engine.dispose()


def test_odeme_hesabi_kalici_silinince_kredi_borcu_ve_odeme_gecmisi_korunur(
    client, test_db_session_fabrikasi, kullanici_token
):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    banka, kredi = _kredi_ve_banka_kur(client, ust)
    gider_kat_id = client.get("/kategoriler?tur=gider", headers=ust).json()[0]["id"]

    # Banka hesabından normal gider + kredi kartında harcama oluştur.
    normal_gider = client.post(
        "/islemler",
        headers=ust,
        json={
            "hesapId": banka["id"],
            "kategoriId": gider_kat_id,
            "tutarKurus": 50_000,
            "tarih": "2026-11-02",
            "aciklama": "Fatura",
        },
    )
    assert normal_gider.status_code == 201
    normal_gider_id = normal_gider.json()["id"]

    assert (
        client.post(
            "/islemler",
            headers=ust,
            json={
                "hesapId": kredi["id"],
                "kategoriId": gider_kat_id,
                "tutarKurus": 400_000,
                "tarih": "2026-11-05",
                "aciklama": "Kart harcamasi",
            },
        ).status_code
        == 201
    )

    ekstre = client.post(
        "/kredi-ekstreleri",
        headers=ust,
        json={
            "krediHesapId": kredi["id"],
            "donem": "2026-11",
            "ekstreBorcuKurus": 400_000,
            "asgariOdemeKurus": 80_000,
            "sonOdemeTarihi": "2026-11-25",
            "aylikFaizOraniBp": 300,
        },
    ).json()

    odeme = client.post(
        f"/kredi-ekstreleri/{ekstre['id']}/odeme",
        headers=ust,
        json={
            "odemeHesapId": banka["id"],
            "odemeTipi": "ozel",
            "tutarKurus": 150_000,
            "tarih": "2026-11-18",
            "aciklama": "Bankadan kart odemesi",
        },
    )
    assert odeme.status_code == 201
    odeme_islem_id = odeme.json()["islem"]["id"]
    assert odeme.json()["krediKartGuncelBorcKurus"] == 250_000

    # Banka hesabı arşivlenir ve 31 gün sonra kalıcı temizlenir.
    assert client.delete(f"/hesaplar/{banka['id']}", headers=ust).status_code == 200
    db = test_db_session_fabrikasi()
    try:
        sonuc = suresi_dolan_arsivleri_temizle(
            db, simdi=datetime.now(timezone.utc) + timedelta(days=31)
        )
        assert sonuc["hesap"] == 1
        assert db.get(HesapDB, banka["id"]) is None
        assert db.get(IslemDB, normal_gider_id) is None

        korunan = db.get(IslemDB, odeme_islem_id)
        assert korunan is not None
        assert korunan.hesap_id is None
        assert korunan.hesap_adi_anlik == "Vadesiz Banka"
        assert korunan.karsi_hesap_id == kredi["id"]
    finally:
        db.close()

    # Kredi kartı borcu artmamış olmalı (400_000 - 150_000 = 250_000).
    kart_sonra = client.get(f"/hesaplar/{kredi['id']}", headers=ust).json()
    assert kart_sonra["borcKurus"] == 250_000

    # Ekstre detayı ve kart işlem geçmişi silinen hesap etiketiyle tutarlı kalır.
    ekstre_detay = client.get(
        f"/kredi-ekstreleri/{ekstre['id']}", headers=ust
    ).json()
    assert ekstre_detay["ekstre"]["odenenKurus"] == 150_000
    assert ekstre_detay["ekstre"]["guncelKartBorcuKurus"] == 250_000
    assert len(ekstre_detay["hareketler"]) == 1
    assert ekstre_detay["hareketler"][0]["hesapId"] is None
    assert ekstre_detay["hareketler"][0]["hesapAdi"] == "Silinmiş hesap: Vadesiz Banka"

    kart_gecmisi = client.get(
        f"/hesaplar/{kredi['id']}/islemler", headers=ust
    ).json()
    odeme_satiri = next(h for h in kart_gecmisi if h["id"] == odeme_islem_id)
    assert odeme_satiri["hesapAdi"] == "Silinmiş hesap: Vadesiz Banka"


def test_borcu_olmayan_karta_ekstre_ve_faiz_tutarliligi(client, kullanici_token):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    _, kredi = _kredi_ve_banka_kur(client, ust, kredi_acilis_kurus=0)
    gider_kat_id = client.get("/kategoriler?tur=gider", headers=ust).json()[0]["id"]

    # 1) Borcu 0 olan karta pozitif ekstre borcu reddedilir (422).
    assert (
        client.post(
            "/kredi-ekstreleri",
            headers=ust,
            json={
                "krediHesapId": kredi["id"],
                "donem": "2026-10",
                "ekstreBorcuKurus": 50_000,
                "asgariOdemeKurus": 10_000,
                "sonOdemeTarihi": "2026-10-25",
                "aylikFaizOraniBp": 300,
            },
        ).status_code
        == 422
    )

    # 0 TL ekstre girilebilir ve faiz devrinde 0 faiz üretir.
    sifir_ekstre = client.post(
        "/kredi-ekstreleri",
        headers=ust,
        json={
            "krediHesapId": kredi["id"],
            "donem": "2026-10",
            "ekstreBorcuKurus": 0,
            "asgariOdemeKurus": 0,
            "sonOdemeTarihi": "2026-10-25",
            "aylikFaizOraniBp": 350,
        },
    )
    assert sifir_ekstre.status_code == 201
    sifir_faiz = client.post(
        f"/kredi-ekstreleri/{sifir_ekstre.json()['id']}/faiz-uygula",
        headers=ust,
    )
    assert sifir_faiz.status_code == 200
    assert sifir_faiz.json()["uygulananFaizKurus"] == 0
    assert sifir_faiz.json()["faizIslemi"] is None

    # 2) 100_000 kr harcama sonrası 120_000 kr ekstre borcu reddedilir (422).
    harcama = client.post(
        "/islemler",
        headers=ust,
        json={
            "hesapId": kredi["id"],
            "kategoriId": gider_kat_id,
            "tutarKurus": 100_000,
            "tarih": "2026-11-05",
            "aciklama": "Giyim",
        },
    ).json()
    assert (
        client.post(
            "/kredi-ekstreleri",
            headers=ust,
            json={
                "krediHesapId": kredi["id"],
                "donem": "2026-11",
                "ekstreBorcuKurus": 120_000,
                "asgariOdemeKurus": 20_000,
                "sonOdemeTarihi": "2026-11-25",
                "aylikFaizOraniBp": 300,
            },
        ).status_code
        == 422
    )

    # Geçerli ekstre oluşturulduktan sonra ekstre dönemindeki harcama silinemez (409)
    # ve kart borcu (100_000) bozulmadan korunur.
    kasim = client.post(
        "/kredi-ekstreleri",
        headers=ust,
        json={
            "krediHesapId": kredi["id"],
            "donem": "2026-11",
            "ekstreBorcuKurus": 100_000,
            "asgariOdemeKurus": 20_000,
            "sonOdemeTarihi": "2026-11-25",
            "aylikFaizOraniBp": 300,
        },
    ).json()
    assert kasim["id"] > 0
    assert client.delete(f"/islemler/{harcama['id']}", headers=ust).status_code == 409
    assert client.get(f"/hesaplar/{kredi['id']}", headers=ust).json()["borcKurus"] == 100_000


def test_birden_fazla_donem_devri_yeni_harcama_ve_gecmis_donem_engeli(
    client, kullanici_token
):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    banka, kredi = _kredi_ve_banka_kur(client, ust)
    gider_kat_id = client.get("/kategoriler?tur=gider", headers=ust).json()[0]["id"]

    # 1. dönem (2026-11): 500_000 harcama, 100_000 ödeme -> kalan 400_000.
    assert (
        client.post(
            "/islemler",
            headers=ust,
            json={
                "hesapId": kredi["id"],
                "kategoriId": gider_kat_id,
                "tutarKurus": 500_000,
                "tarih": "2026-11-05",
                "aciklama": "Kasim harcama",
            },
        ).status_code
        == 201
    )
    ekstre1 = client.post(
        "/kredi-ekstreleri",
        headers=ust,
        json={
            "krediHesapId": kredi["id"],
            "donem": "2026-11",
            "ekstreBorcuKurus": 500_000,
            "asgariOdemeKurus": 100_000,
            "sonOdemeTarihi": "2026-11-25",
            "aylikFaizOraniBp": 300,
        },
    ).json()
    assert (
        client.post(
            f"/kredi-ekstreleri/{ekstre1['id']}/odeme",
            headers=ust,
            json={
                "odemeHesapId": banka["id"],
                "odemeTipi": "asgari",
                "tarih": "2026-11-20",
            },
        ).status_code
        == 201
    )

    # Aralık içinde 200_000 yeni harcama yapılır.
    assert (
        client.post(
            "/islemler",
            headers=ust,
            json={
                "hesapId": kredi["id"],
                "kategoriId": gider_kat_id,
                "tutarKurus": 200_000,
                "tarih": "2026-12-07",
                "aciklama": "Aralik harcama",
            },
        ).status_code
        == 201
    )

    # Devreden 400_000 * %3 = 12_000 -> devreden toplam 412_000 + yeni 200_000 = 612_000.
    # Devreden tutarın altına (300_000) yeni ekstre açılamaz (422) ve rollback ile 1. dönem kilitlenmez.
    hatali_aralik = client.post(
        "/kredi-ekstreleri",
        headers=ust,
        json={
            "krediHesapId": kredi["id"],
            "donem": "2026-12",
            "ekstreBorcuKurus": 300_000,
            "asgariOdemeKurus": 50_000,
            "sonOdemeTarihi": "2026-12-25",
            "aylikFaizOraniBp": 400,
        },
    )
    assert hatali_aralik.status_code == 422

    # Rollback sonrası 2026-11 hâlâ tek seferlik devir için temiz durumda olmalıdır.
    kasim_kontrol = client.get(
        f"/kredi-ekstreleri/{ekstre1['id']}", headers=ust
    ).json()
    assert kasim_kontrol["ekstre"]["faizUygulandiMi"] is False

    # 2. dönem (2026-12) doğru toplamla (612_000) açılır.
    ekstre2 = client.post(
        "/kredi-ekstreleri",
        headers=ust,
        json={
            "krediHesapId": kredi["id"],
            "donem": "2026-12",
            "ekstreBorcuKurus": 612_000,
            "asgariOdemeKurus": 120_000,
            "sonOdemeTarihi": "2026-12-25",
            "aylikFaizOraniBp": 400,
        },
    )
    assert ekstre2.status_code == 201
    ekstre2_id = ekstre2.json()["id"]

    # Daha yeni dönem varken geçmiş döneme (2026-10) ekstre eklenemez (409).
    assert (
        client.post(
            "/kredi-ekstreleri",
            headers=ust,
            json={
                "krediHesapId": kredi["id"],
                "donem": "2026-10",
                "ekstreBorcuKurus": 100_000,
                "asgariOdemeKurus": 20_000,
                "sonOdemeTarihi": "2026-10-25",
                "aylikFaizOraniBp": 300,
            },
        ).status_code
        == 409
    )

    # Aralıkta 212_000 öde -> kalan 400_000; Ocak 2027 (%0 faizli) eklenince
    # Aralık kendi %4 oranıyla 16_000 faiz üretir (toplam 416_000); Kasım bir daha faizlenmez.
    assert (
        client.post(
            f"/kredi-ekstreleri/{ekstre2_id}/odeme",
            headers=ust,
            json={
                "odemeHesapId": banka["id"],
                "odemeTipi": "ozel",
                "tutarKurus": 212_000,
                "tarih": "2026-12-21",
            },
        ).status_code
        == 201
    )
    ekstre3 = client.post(
        "/kredi-ekstreleri",
        headers=ust,
        json={
            "krediHesapId": kredi["id"],
            "donem": "2027-01",
            "ekstreBorcuKurus": 416_000,
            "asgariOdemeKurus": 80_000,
            "sonOdemeTarihi": "2027-01-25",
            "aylikFaizOraniBp": 0,
        },
    )
    assert ekstre3.status_code == 201

    kasim_son = client.get(f"/kredi-ekstreleri/{ekstre1['id']}", headers=ust).json()
    aralik_son = client.get(f"/kredi-ekstreleri/{ekstre2_id}", headers=ust).json()
    assert kasim_son["ekstre"]["uygulananFaizKurus"] == 12_000
    assert aralik_son["ekstre"]["uygulananFaizKurus"] == 16_000
    assert aralik_son["ekstre"]["devredenBorcKurus"] == 416_000
    assert client.get(f"/hesaplar/{kredi['id']}", headers=ust).json()["borcKurus"] == 416_000

    # Aylık raporlarda her devir faizi yalnızca sonraki ayına 1 kez yazılır.
    rapor_aralik = client.get("/raporlar/aylik-kategoriler?ay=2026-12", headers=ust).json()
    rapor_ocak = client.get("/raporlar/aylik-kategoriler?ay=2027-01", headers=ust).json()
    aralik_faiz = next(
        k for k in rapor_aralik["kategoriler"] if k["tur"] == "kredi_faizi"
    )
    ocak_faiz = next(
        k for k in rapor_ocak["kategoriler"] if k["tur"] == "kredi_faizi"
    )
    assert aralik_faiz["toplamKurus"] == 12_000
    assert ocak_faiz["toplamKurus"] == 16_000


def test_ekstreli_ve_odenmis_kart_harcamasi_korunur_yeni_harcama_tutarli_kalir(
    client, kullanici_token
):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    banka, kredi = _kredi_ve_banka_kur(client, ust)
    gider_kategorileri = client.get("/kategoriler?tur=gider", headers=ust).json()
    kat1_id = gider_kategorileri[0]["id"]
    kat2_id = (
        gider_kategorileri[1]["id"]
        if len(gider_kategorileri) > 1
        else kat1_id
    )

    harcama1 = client.post(
        "/islemler",
        headers=ust,
        json={
            "hesapId": kredi["id"],
            "kategoriId": kat1_id,
            "tutarKurus": 400_000,
            "tarih": "2026-11-05",
            "aciklama": "Telefon",
        },
    )
    assert harcama1.status_code == 201
    harcama1_id = harcama1.json()["id"]

    ekstre = client.post(
        "/kredi-ekstreleri",
        headers=ust,
        json={
            "krediHesapId": kredi["id"],
            "donem": "2026-11",
            "ekstreBorcuKurus": 400_000,
            "asgariOdemeKurus": 80_000,
            "sonOdemeTarihi": "2026-11-25",
            "aylikFaizOraniBp": 300,
        },
    ).json()

    # 300_000 öde -> kalan kart borcu = 100_000.
    assert (
        client.post(
            f"/kredi-ekstreleri/{ekstre['id']}/odeme",
            headers=ust,
            json={
                "odemeHesapId": banka["id"],
                "odemeTipi": "ozel",
                "tutarKurus": 300_000,
                "tarih": "2026-11-20",
            },
        ).status_code
        == 201
    )
    assert client.get(f"/hesaplar/{kredi['id']}", headers=ust).json()["borcKurus"] == 100_000

    # 1) Ödenmiş/ekstreye alınmış harcama silinemez -> 409.
    assert client.delete(f"/islemler/{harcama1_id}", headers=ust).status_code == 409

    # 2) Tutarı azaltılamaz -> 409.
    assert (
        client.put(
            f"/islemler/{harcama1_id}",
            headers=ust,
            json={
                "hesapId": kredi["id"],
                "kategoriId": kat1_id,
                "tutarKurus": 200_000,
                "tarih": "2026-11-05",
                "aciklama": "Azaltma denemesi",
            },
        ).status_code
        == 409
    )

    # 3) Başka hesaba (banka hesabına) taşınamaz -> 409.
    assert (
        client.put(
            f"/islemler/{harcama1_id}",
            headers=ust,
            json={
                "hesapId": banka["id"],
                "kategoriId": kat1_id,
                "tutarKurus": 400_000,
                "tarih": "2026-11-05",
                "aciklama": "Hesap tasima denemesi",
            },
        ).status_code
        == 409
    )

    # 4) Tarihi sonraki döneme kaydırılamaz -> 409.
    assert (
        client.put(
            f"/islemler/{harcama1_id}",
            headers=ust,
            json={
                "hesapId": kredi["id"],
                "kategoriId": kat1_id,
                "tutarKurus": 400_000,
                "tarih": "2026-12-05",
                "aciklama": "Tarih tasima denemesi",
            },
        ).status_code
        == 409
    )

    # 5) Yalnızca açıklama veya gider kategorisi değişimi güvenle izin verir -> 200.
    not_duzenle = client.put(
        f"/islemler/{harcama1_id}",
        headers=ust,
        json={
            "hesapId": kredi["id"],
            "kategoriId": kat2_id,
            "tutarKurus": 400_000,
            "tarih": "2026-11-05",
            "aciklama": "Telefon (taksitsiz)",
        },
    )
    assert not_duzenle.status_code == 200
    assert client.get(f"/hesaplar/{kredi['id']}", headers=ust).json()["borcKurus"] == 100_000

    # 6) Ardından yeni dönem içi harcama (200_000) eklenir -> toplam borç 300_000 olur.
    harcama2 = client.post(
        "/islemler",
        headers=ust,
        json={
            "hesapId": kredi["id"],
            "kategoriId": kat1_id,
            "tutarKurus": 200_000,
            "tarih": "2026-12-05",
            "aciklama": "Yeni harcama",
        },
    )
    assert harcama2.status_code == 201
    harcama2_id = harcama2.json()["id"]
    assert client.get(f"/hesaplar/{kredi['id']}", headers=ust).json()["borcKurus"] == 300_000

    # 7) Henüz ekstreye alınmamış yeni harcama düzenlenebilir (180_000)...
    duzenle2 = client.put(
        f"/islemler/{harcama2_id}",
        headers=ust,
        json={
            "hesapId": kredi["id"],
            "kategoriId": kat1_id,
            "tutarKurus": 180_000,
            "tarih": "2026-12-06",
            "aciklama": "Duzenlenen yeni harcama",
        },
    )
    assert duzenle2.status_code == 200
    assert client.get(f"/hesaplar/{kredi['id']}", headers=ust).json()["borcKurus"] == 280_000

    # ...ancak geçmiş ekstre dönemine (2026-11) taşınamaz (409)...
    assert (
        client.put(
            f"/islemler/{harcama2_id}",
            headers=ust,
            json={
                "hesapId": kredi["id"],
                "kategoriId": kat1_id,
                "tutarKurus": 180_000,
                "tarih": "2026-11-15",
                "aciklama": "Gecmis doneme tasima",
            },
        ).status_code
        == 409
    )

    # ...ve ekstreye girmemiş yeni harcama silinince borç tutarlı biçimde 100_000'e döner.
    assert client.delete(f"/islemler/{harcama2_id}", headers=ust).status_code == 204
    assert client.get(f"/hesaplar/{kredi['id']}", headers=ust).json()["borcKurus"] == 100_000


def test_kredi_karti_acilis_borcu_ekstre_ve_odemeleri_bozamaz(
    client, kullanici_token
):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    banka, kredi = _kredi_ve_banka_kur(client, ust, kredi_acilis_kurus=300_000)

    ekstre = client.post(
        "/kredi-ekstreleri",
        headers=ust,
        json={
            "krediHesapId": kredi["id"],
            "donem": "2026-11",
            "ekstreBorcuKurus": 300_000,
            "asgariOdemeKurus": 60_000,
            "sonOdemeTarihi": "2026-11-25",
            "aylikFaizOraniBp": 300,
        },
    ).json()

    assert (
        client.post(
            f"/kredi-ekstreleri/{ekstre['id']}/odeme",
            headers=ust,
            json={
                "odemeHesapId": banka["id"],
                "odemeTipi": "ozel",
                "tutarKurus": 150_000,
                "tarih": "2026-11-20",
            },
        ).status_code
        == 201
    )

    # Ödemelerin / açık ekstrenin kalan borcunun altına açılış borcu çekilemez -> 409.
    assert (
        client.put(
            f"/hesaplar/{kredi['id']}",
            headers=ust,
            json={
                "ad": "Bonus Kart",
                "acilisKurus": 100_000,
                "krediLimitiKurus": 2_000_000,
            },
        ).status_code
        == 409
    )

    # Açılış borcu korunurken ad ve limit güncellenebilir -> 200.
    ad_limit = client.put(
        f"/hesaplar/{kredi['id']}",
        headers=ust,
        json={
            "ad": "Bonus Platinum",
            "acilisKurus": 300_000,
            "krediLimitiKurus": 3_000_000,
        },
    )
    assert ad_limit.status_code == 200
    assert ad_limit.json()["ad"] == "Bonus Platinum"

    # Ekstre faizle devrettikten sonra açılış borcu artırılamaz ve azaltılamaz -> 409.
    assert (
        client.post(
            f"/kredi-ekstreleri/{ekstre['id']}/faiz-uygula", headers=ust
        ).status_code
        == 200
    )
    assert (
        client.put(
            f"/hesaplar/{kredi['id']}",
            headers=ust,
            json={
                "ad": "Bonus Platinum",
                "acilisKurus": 350_000,
                "krediLimitiKurus": 3_000_000,
            },
        ).status_code
        == 409
    )


def test_ekstreli_doneme_geriye_donuk_ve_tekrarlayan_harcama_409_acik_donemde_serbest(
    client, test_db_session_fabrikasi, tohum_kullanicilar, kullanici_token
):
    _, ayse, _ = tohum_kullanicilar
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    _, kredi = _kredi_ve_banka_kur(client, ust, kredi_acilis_kurus=200_000)
    gider_kat_id = client.get("/kategoriler?tur=gider", headers=ust).json()[0]["id"]

    ekstre = client.post(
        "/kredi-ekstreleri",
        headers=ust,
        json={
            "krediHesapId": kredi["id"],
            "donem": "2026-11",
            "ekstreBorcuKurus": 200_000,
            "asgariOdemeKurus": 40_000,
            "sonOdemeTarihi": "2026-11-25",
            "aylikFaizOraniBp": 300,
        },
    )
    assert ekstre.status_code == 201

    # 1) Ekstre ayı (2026-11) ve önceki ay (2026-10) için geriye dönük harcama 409 ile reddedilir.
    for hatali_tarih in ("2026-11-20", "2026-10-15"):
        red = client.post(
            "/islemler",
            headers=ust,
            json={
                "hesapId": kredi["id"],
                "kategoriId": gider_kat_id,
                "tutarKurus": 25_000,
                "tarih": hatali_tarih,
                "aciklama": "Geriye donuk deneme",
            },
        )
        assert red.status_code == 409

    # 2) Tekrarlayan şablon üretimi de ekstreli veya önceki döneme düşerse 409 döner.
    db = test_db_session_fabrikasi()
    try:
        simdi = datetime.now(timezone.utc).isoformat()
        ayni_ay_sablon = TekrarlayanIslemDB(
            kullanici_id=ayse.id,
            hesap_id=kredi["id"],
            kategori_id=gider_kat_id,
            tutar_kurus=30_000,
            aciklama="Ekstre ayi abonelik",
            siklik="aylik",
            baslangic_tarihi="2026-11-28",
            sonraki_tarih="2026-11-28",
            olusturma_zamani=simdi,
        )
        onceki_ay_sablon = TekrarlayanIslemDB(
            kullanici_id=ayse.id,
            hesap_id=kredi["id"],
            kategori_id=gider_kat_id,
            tutar_kurus=30_000,
            aciklama="Onceki ay abonelik",
            siklik="aylik",
            baslangic_tarihi="2026-10-28",
            sonraki_tarih="2026-10-28",
            olusturma_zamani=simdi,
        )
        acik_ay_sablon = TekrarlayanIslemDB(
            kullanici_id=ayse.id,
            hesap_id=kredi["id"],
            kategori_id=gider_kat_id,
            tutar_kurus=35_000,
            aciklama="Aralik abonelik",
            siklik="aylik",
            baslangic_tarihi="2026-12-10",
            sonraki_tarih="2026-12-10",
            olusturma_zamani=simdi,
        )
        db.add_all([ayni_ay_sablon, onceki_ay_sablon, acik_ay_sablon])
        db.commit()
        for sablon, donem_etiketi in (
            (ayni_ay_sablon, "2026-11"),
            (onceki_ay_sablon, "2026-10"),
        ):
            with pytest.raises(HTTPException) as exc_info:
                IslemServisi(db, ayse.id).tekrarlayan_sablondan_islem_uret(
                    sablon.id, donem_etiketi
                )
            assert exc_info.value.status_code == 409

        # Açık dönemdeki tekrarlayan üretim başarılı olur (2026-12).
        uretilen = IslemServisi(db, ayse.id).tekrarlayan_sablondan_islem_uret(
            acik_ay_sablon.id, "2026-12"
        )
        assert uretilen.tutar_kurus == 35_000
        assert uretilen.tarih == "2026-12-10"
    finally:
        db.close()

    # 3) Açık döneme (2026-12) yeni elle kart harcaması eklenebilir ve borç tutarlı artar.
    acik_harcama = client.post(
        "/islemler",
        headers=ust,
        json={
            "hesapId": kredi["id"],
            "kategoriId": gider_kat_id,
            "tutarKurus": 50_000,
            "tarih": "2026-12-05",
            "aciklama": "Acik donem harcama",
        },
    )
    assert acik_harcama.status_code == 201
    # 200_000 acilis + 35_000 tekrarlayan + 50_000 elle = 285_000 kr.
    assert client.get(f"/hesaplar/{kredi['id']}", headers=ust).json()["borcKurus"] == 285_000
