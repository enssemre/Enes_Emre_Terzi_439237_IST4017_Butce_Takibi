"""E4 CSV dışa aktarma, sütun eşleştirmeli önizleme, tekrar kontrolü ve atomik içe aktarma testleri."""

import asyncio
import csv
import io

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select

from app.orm_modeller import IslemDB
from app.rotalar.csv_aktarim import _sinirli_dosya_oku
from app.servisler.csv_servisi import AZAMI_CSV_BOYUT_BAYT


def _ayse_hesap_ve_kategoriler(client, ust):
    hesap_id = client.get("/hesaplar", headers=ust).json()[0]["id"]
    gider_kat_id = client.get("/kategoriler?tur=gider", headers=ust).json()[0]["id"]
    gelir_kat_id = client.post(
        "/kategoriler",
        headers=ust,
        json={"ad": "Maas", "tur": "gelir"},
    ).json()["id"]
    return hesap_id, gider_kat_id, gelir_kat_id


def test_csv_disa_aktar_yetki_sahiplik_filtre_ve_formul_kacisi(
    client, kullanici_token, ikinci_kullanici_token, yonetici_token
):
    assert client.get("/csv/disa-aktar").status_code == 401
    assert (
        client.get(
            "/csv/disa-aktar",
            headers={"Authorization": f"Bearer {yonetici_token}"},
        ).status_code
        == 403
    )

    ayse_ust = {"Authorization": f"Bearer {kullanici_token}"}
    mehmet_ust = {"Authorization": f"Bearer {ikinci_kullanici_token}"}
    ayse_hesap, ayse_gider, ayse_gelir = _ayse_hesap_ve_kategoriler(client, ayse_ust)

    mehmet_hesap = client.post(
        "/hesaplar",
        headers=mehmet_ust,
        json={"ad": "Mehmet Banka", "tur": "banka", "acilisKurus": 50_000},
    ).json()["id"]
    mehmet_kat = client.get("/kategoriler?tur=gider", headers=mehmet_ust).json()[0]["id"]

    assert (
        client.post(
            "/islemler",
            headers=ayse_ust,
            json={
                "hesapId": ayse_hesap,
                "kategoriId": ayse_gider,
                "tutarKurus": 12_550,
                "tarih": "2026-12-10",
                "aciklama": "=CMD|'/C calc'!A0",
            },
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/islemler",
            headers=ayse_ust,
            json={
                "hesapId": ayse_hesap,
                "kategoriId": ayse_gelir,
                "tutarKurus": 250_000,
                "tarih": "2026-12-01",
                "aciklama": "Aralik maasi",
            },
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/islemler",
            headers=mehmet_ust,
            json={
                "hesapId": mehmet_hesap,
                "kategoriId": mehmet_kat,
                "tutarKurus": 99_900,
                "tarih": "2026-12-10",
                "aciklama": "Mehmet gizli harcama",
            },
        ).status_code
        == 201
    )

    yanit = client.get("/csv/disa-aktar", headers=ayse_ust)
    assert yanit.status_code == 200
    assert yanit.headers["content-type"].startswith("text/csv")
    assert "attachment;" in yanit.headers["content-disposition"]

    metin = yanit.text.lstrip("\ufeff")
    satirlar = list(csv.DictReader(io.StringIO(metin)))
    assert len(satirlar) == 2
    assert all("Mehmet gizli harcama" not in s["aciklama"] for s in satirlar)
    assert satirlar[0]["aciklama"] == "'=CMD|'/C calc'!A0"
    assert satirlar[0]["tutar_tl"] == "125,50"
    assert satirlar[0]["tutar_kurus"] == "12550"

    sadece_gider = client.get("/csv/disa-aktar?tur=gider", headers=ayse_ust)
    gider_satirlari = list(
        csv.DictReader(io.StringIO(sadece_gider.text.lstrip("\ufeff")))
    )
    assert len(gider_satirlari) == 1
    assert gider_satirlari[0]["tur"] == "gider"


def test_csv_onizleme_turkce_bicim_tekrar_tespiti_ve_secilemez_kurallari(
    client, kullanici_token
):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    hesap_id, gider_kat_id, gelir_kat_id = _ayse_hesap_ve_kategoriler(client, ust)

    silinen_kat_id = client.post(
        "/kategoriler",
        headers=ust,
        json={"ad": "EskiAbone", "tur": "gider"},
    ).json()["id"]
    assert client.delete(f"/kategoriler/{silinen_kat_id}", headers=ust).status_code == 204

    mevcut = client.post(
        "/islemler",
        headers=ust,
        json={
            "hesapId": hesap_id,
            "kategoriId": gider_kat_id,
            "tutarKurus": 85_000,
            "tarih": "2026-12-03",
            "aciklama": "Market fis",
        },
    ).json()

    csv_icerik = "\n".join(
        [
            "Islem Tarihi;Tutar;Aciklama;Kategori",
            "03.12.2026;-850,00;Market fis;Market",
            "05.12.2026;-1.250,50;Kira odemesi;Market",
            "05.12.2026;-1.250,50;Kira odemesi;Market",
            "06/12/2026;+3.500,00;Maas girisi;Maas",
            "31.02.2026;-50,00;Gecersiz tarih;Market",
            "07.12.2026;-100,00;Bilinmeyen kategori;EskiAbone",
            "08.12.2026;abc;Bozuk tutar;Market",
        ]
    ).encode("utf-8")

    yanit = client.post(
        "/csv/onizle",
        headers=ust,
        files={"dosya": ("ekstre.csv", csv_icerik, "text/csv")},
        data={
            "hesapId": str(hesap_id),
            "tarihSutunu": "Islem Tarihi",
            "tutarSutunu": "Tutar",
            "aciklamaSutunu": "Aciklama",
            "kategoriSutunu": "Kategori",
            "varsayilanGiderKategoriId": str(gider_kat_id),
            "varsayilanGelirKategoriId": str(gelir_kat_id),
        },
    )
    assert yanit.status_code == 200
    govde = yanit.json()
    assert govde["ayirici"] == ";"
    assert govde["toplamSatir"] == 7
    assert govde["aktarilabilirSayisi"] == 3
    assert govde["supheliTekrarSayisi"] == 2
    assert govde["hataliSayisi"] == 2
    assert govde["bilgiNotu"] is None

    satirlar = {s["satirNo"]: s for s in govde["satirlar"]}
    assert satirlar[1]["durum"] == "supheli_tekrar"
    assert satirlar[1]["secilebilirMi"] is False
    assert satirlar[1]["eslesenIslemId"] == mevcut["id"]

    assert satirlar[2]["durum"] == "aktarilabilir"
    assert satirlar[2]["secilebilirMi"] is True
    assert satirlar[2]["tarih"] == "2026-12-05"
    assert satirlar[2]["tutarKurus"] == 125_050
    assert satirlar[2]["tur"] == "gider"

    assert satirlar[3]["durum"] == "supheli_tekrar"
    assert satirlar[3]["secilebilirMi"] is False

    assert satirlar[4]["durum"] == "aktarilabilir"
    assert satirlar[4]["secilebilirMi"] is True
    assert satirlar[4]["tur"] == "gelir"
    assert satirlar[4]["tutarKurus"] == 350_000

    assert satirlar[5]["durum"] == "hatali"
    assert satirlar[5]["secilebilirMi"] is False
    # Silinen kategori arşivde olmadığı için varsayılan gider kategorisine (Market) düşer.
    assert satirlar[6]["durum"] == "aktarilabilir"
    assert satirlar[6]["secilebilirMi"] is True
    assert satirlar[6]["kategoriId"] == gider_kat_id
    assert satirlar[7]["durum"] == "hatali"
    assert satirlar[7]["secilebilirMi"] is False

    # Varsayılan gider kategorisi verilmezse bilinmeyen kategori satırı hatalı işaretlenir.
    varsayilansiz = client.post(
        "/csv/onizle",
        headers=ust,
        files={"dosya": ("ekstre.csv", csv_icerik, "text/csv")},
        data={
            "hesapId": str(hesap_id),
            "tarihSutunu": "Islem Tarihi",
            "tutarSutunu": "Tutar",
            "aciklamaSutunu": "Aciklama",
            "kategoriSutunu": "Kategori",
            "varsayilanGelirKategoriId": str(gelir_kat_id),
        },
    )
    assert varsayilansiz.status_code == 200
    v_satirlar = {s["satirNo"]: s for s in varsayilansiz.json()["satirlar"]}
    assert v_satirlar[6]["durum"] == "hatali"
    assert v_satirlar[6]["secilebilirMi"] is False


def test_csv_kredi_hesabi_pozitif_gider_ve_negatif_gelir_yorumu(
    client, kullanici_token
):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    _, gider_kat_id, gelir_kat_id = _ayse_hesap_ve_kategoriler(client, ust)

    kredi_id = client.post(
        "/hesaplar",
        headers=ust,
        json={"ad": "Kart CSV", "tur": "kredi", "acilisKurus": 100_000},
    ).json()["id"]

    # Tüm hesap türlerinde ortak işaret kuralı: negatif -> gider, pozitif -> gelir.
    csv_icerik = "\n".join(
        [
            "Tarih,Tutar,Aciklama",
            "2026-12-05,-450.75,Kart harcama",
            "2026-12-06,+120.00,Kart borc azaltma",
        ]
    ).encode("utf-8")

    onizle = client.post(
        "/csv/onizle",
        headers=ust,
        files={"dosya": ("kart.csv", csv_icerik, "text/csv")},
        data={
            "hesapId": str(kredi_id),
            "tarihSutunu": "Tarih",
            "tutarSutunu": "Tutar",
            "aciklamaSutunu": "Aciklama",
            "varsayilanGiderKategoriId": str(gider_kat_id),
            "varsayilanGelirKategoriId": str(gelir_kat_id),
        },
    )
    assert onizle.status_code == 200
    govde = onizle.json()
    assert govde["bilgiNotu"] is None
    assert govde["aktarilabilirSayisi"] == 2
    assert govde["hataliSayisi"] == 0

    satirlar = {s["satirNo"]: s for s in govde["satirlar"]}
    assert satirlar[1]["durum"] == "aktarilabilir"
    assert satirlar[1]["tur"] == "gider"
    assert satirlar[1]["tutarKurus"] == 45_075
    assert satirlar[2]["durum"] == "aktarilabilir"
    assert satirlar[2]["tur"] == "gelir"
    assert satirlar[2]["tutarKurus"] == 12_000

    # Açık Tur sütununda "Iade" satırı hatalı olarak reddedilmeye devam eder.
    iade_csv = "\n".join(
        [
            "Tarih,Tutar,Tur,Aciklama",
            "2026-12-07,100.00,Iade,Magaza iadesi",
        ]
    ).encode("utf-8")
    iade_onizle = client.post(
        "/csv/onizle",
        headers=ust,
        files={"dosya": ("iade.csv", iade_csv, "text/csv")},
        data={
            "hesapId": str(kredi_id),
            "tarihSutunu": "Tarih",
            "tutarSutunu": "Tutar",
            "turSutunu": "Tur",
            "aciklamaSutunu": "Aciklama",
            "varsayilanGiderKategoriId": str(gider_kat_id),
            "varsayilanGelirKategoriId": str(gelir_kat_id),
        },
    )
    assert iade_onizle.status_code == 200
    assert iade_onizle.json()["hataliSayisi"] == 1
    assert iade_onizle.json()["satirlar"][0]["durum"] == "hatali"
    assert iade_onizle.json()["satirlar"][0]["secilebilirMi"] is False


def test_csv_atomik_ice_aktarma_basari_ve_hata_aninda_tam_geri_alma(
    client, test_db_session_fabrikasi, kullanici_token, ikinci_kullanici_token
):
    ayse_ust = {"Authorization": f"Bearer {kullanici_token}"}
    mehmet_ust = {"Authorization": f"Bearer {ikinci_kullanici_token}"}
    hesap_id, gider_kat_id, gelir_kat_id = _ayse_hesap_ve_kategoriler(
        client, ayse_ust
    )

    mehmet_hesap = client.post(
        "/hesaplar",
        headers=mehmet_ust,
        json={"ad": "Mehmet Cuzdan", "tur": "nakit", "acilisKurus": 10_000},
    ).json()["id"]
    assert (
        client.post(
            "/csv/ice-aktar",
            headers=ayse_ust,
            json={
                "hesapId": mehmet_hesap,
                "satirlar": [
                    {
                        "satirNo": 1,
                        "tarih": "2026-12-05",
                        "tur": "gider",
                        "tutarKurus": 10_000,
                        "kategoriId": gider_kat_id,
                        "aciklama": "Yetkisiz",
                    }
                ],
            },
        ).status_code
        == 404
    )

    tekrarli_paket = client.post(
        "/csv/ice-aktar",
        headers=ayse_ust,
        json={
            "hesapId": hesap_id,
            "satirlar": [
                {
                    "satirNo": 1,
                    "tarih": "2026-12-05",
                    "tur": "gider",
                    "tutarKurus": 25_000,
                    "kategoriId": gider_kat_id,
                    "aciklama": "Ilk gecerli satir",
                },
                {
                    "satirNo": 2,
                    "tarih": "2026-12-05",
                    "tur": "gider",
                    "tutarKurus": 25_000,
                    "kategoriId": gider_kat_id,
                    "aciklama": "Ilk gecerli satir",
                },
            ],
        },
    )
    assert tekrarli_paket.status_code == 409

    # Kredi hesabına yabancı kategoriyle gelen satır paket bütünlüğünü bozar -> tüm paket geri alınır.
    kredi_id = client.post(
        "/hesaplar",
        headers=ayse_ust,
        json={"ad": "Atomik Kart", "tur": "kredi", "acilisKurus": 50_000},
    ).json()["id"]
    hatali_paket = client.post(
        "/csv/ice-aktar",
        headers=ayse_ust,
        json={
            "hesapId": kredi_id,
            "satirlar": [
                {
                    "satirNo": 1,
                    "tarih": "2026-12-10",
                    "tur": "gider",
                    "tutarKurus": 15_000,
                    "kategoriId": gider_kat_id,
                    "aciklama": "Gecerli satir",
                },
                {
                    "satirNo": 2,
                    "tarih": "2026-12-11",
                    "tur": "gider",
                    "tutarKurus": 10_000,
                    "kategoriId": 999_999,
                    "aciklama": "Olmayan kategori",
                },
            ],
        },
    )
    assert hatali_paket.status_code == 404

    with test_db_session_fabrikasi() as db:
        assert (
            db.scalar(
                select(func.count())
                .select_from(IslemDB)
                .where(IslemDB.kaynak == "csv")
            )
            == 0
        )

    basarili = client.post(
        "/csv/ice-aktar",
        headers=ayse_ust,
        json={
            "hesapId": hesap_id,
            "satirlar": [
                {
                    "satirNo": 1,
                    "tarih": "2026-12-05",
                    "tur": "gider",
                    "tutarKurus": 120_000,
                    "kategoriId": gider_kat_id,
                    "aciklama": "CSV gider",
                },
                {
                    "satirNo": 2,
                    "tarih": "2026-12-06",
                    "tur": "gelir",
                    "tutarKurus": 50_000,
                    "kategoriId": gelir_kat_id,
                    "aciklama": "CSV gelir",
                },
            ],
        },
    )
    assert basarili.status_code == 201
    govde = basarili.json()
    assert govde["eklenenAdet"] == 2
    assert govde["islemler"][0]["kaynak"] == "csv"

    yeniden = client.post(
        "/csv/ice-aktar",
        headers=ayse_ust,
        json={
            "hesapId": hesap_id,
            "satirlar": [
                {
                    "satirNo": 1,
                    "tarih": "2026-12-05",
                    "tur": "gider",
                    "tutarKurus": 120_000,
                    "kategoriId": gider_kat_id,
                    "aciklama": "CSV gider",
                }
            ],
        },
    )
    assert yeniden.status_code == 409

    hesap_detay = client.get(f"/hesaplar/{hesap_id}", headers=ayse_ust).json()
    assert hesap_detay["guncelBakiyeKurus"] == 30_000


def test_csv_sinirli_dosya_oku_tum_dosyayi_bellege_almadan_413_doner():
    class SahteBuyukDosya:
        def __init__(self, toplam_bayt: int) -> None:
            self.kalan = toplam_bayt
            self.okunan_toplam = 0
            self.kapatildi = False

        async def read(self, boyut: int = -1) -> bytes:
            assert boyut > 0
            if self.kalan <= 0:
                return b""
            verilecek = min(boyut, self.kalan)
            self.kalan -= verilecek
            self.okunan_toplam += verilecek
            return b"a" * verilecek

        async def close(self) -> None:
            self.kapatildi = True

    sahte = SahteBuyukDosya(5 * 1024 * 1024)
    with pytest.raises(HTTPException) as hata:
        asyncio.run(_sinirli_dosya_oku(sahte))  # type: ignore[arg-type]

    assert hata.value.status_code == 413
    assert sahte.kapatildi is True
    assert sahte.okunan_toplam <= AZAMI_CSV_BOYUT_BAYT + 1


def test_csv_onizle_2mb_ustu_yuklemeyi_413_ile_reddeder(client, kullanici_token):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    hesap_id, gider_kat_id, _ = _ayse_hesap_ve_kategoriler(client, ust)

    buyuk_icerik = b"Tarih,Tutar,Aciklama\n" + (b"x" * (AZAMI_CSV_BOYUT_BAYT + 10))
    yanit = client.post(
        "/csv/onizle",
        headers=ust,
        files={"dosya": ("buyuk.csv", buyuk_icerik, "text/csv")},
        data={
            "hesapId": str(hesap_id),
            "tarihSutunu": "Tarih",
            "tutarSutunu": "Tutar",
            "aciklamaSutunu": "Aciklama",
            "varsayilanGiderKategoriId": str(gider_kat_id),
        },
    )
    assert yanit.status_code == 413


def test_csv_tekrar_politikasi_farkli_aciklama_serbest_normalize_ve_bos_engelli(
    client, test_db_session_fabrikasi, kullanici_token
):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    hesap_id, gider_kat_id, _ = _ayse_hesap_ve_kategoriler(client, ust)

    # DB'de aynı gün, aynı tutar, aynı türde iki kayıt: biri 'Kahve', biri boş açıklamalı
    assert (
        client.post(
            "/islemler",
            headers=ust,
            json={
                "hesapId": hesap_id,
                "kategoriId": gider_kat_id,
                "tutarKurus": 5_000,
                "tarih": "2026-12-12",
                "aciklama": "Kahve",
            },
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/islemler",
            headers=ust,
            json={
                "hesapId": hesap_id,
                "kategoriId": gider_kat_id,
                "tutarKurus": 8_000,
                "tarih": "2026-12-12",
                "aciklama": "",
            },
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/islemler",
            headers=ust,
            json={
                "hesapId": hesap_id,
                "kategoriId": gider_kat_id,
                "tutarKurus": 12_000,
                "tarih": "2026-12-12",
                "aciklama": "Market fis",
            },
        ).status_code
        == 201
    )

    csv_icerik = "\n".join(
        [
            "Tarih;Tutar;Aciklama",
            "12.12.2026;-50,00;Taksi",  # farklı açıklama -> aktarilabilir
            "12.12.2026;-50,00;Kitap",  # dosya içi farklı açıklama -> aktarilabilir
            "12.12.2026;-120,00;  MARKET   FİS  ",  # normalize eşleşme -> supheli_tekrar
            "12.12.2026;-80,00;   ",  # boş açıklama DB eşleşmesi -> supheli_tekrar
            "13.12.2026;-40,00;",  # ilk boş açıklama -> aktarilabilir
            "13.12.2026;-40,00;  ",  # dosya içi ikinci boş açıklama -> supheli_tekrar
        ]
    ).encode("utf-8")

    onizle = client.post(
        "/csv/onizle",
        headers=ust,
        files={"dosya": ("tekrar.csv", csv_icerik, "text/csv")},
        data={
            "hesapId": str(hesap_id),
            "tarihSutunu": "Tarih",
            "tutarSutunu": "Tutar",
            "aciklamaSutunu": "Aciklama",
            "varsayilanGiderKategoriId": str(gider_kat_id),
        },
    )
    assert onizle.status_code == 200
    govde = onizle.json()
    assert govde["aktarilabilirSayisi"] == 3
    assert govde["supheliTekrarSayisi"] == 3
    assert govde["hataliSayisi"] == 0

    satirlar = {s["satirNo"]: s for s in govde["satirlar"]}
    assert satirlar[1]["durum"] == "aktarilabilir"
    assert satirlar[2]["durum"] == "aktarilabilir"
    assert satirlar[3]["durum"] == "supheli_tekrar"
    assert satirlar[3]["secilebilirMi"] is False
    assert satirlar[4]["durum"] == "supheli_tekrar"
    assert satirlar[4]["secilebilirMi"] is False
    assert satirlar[5]["durum"] == "aktarilabilir"
    assert satirlar[6]["durum"] == "supheli_tekrar"
    assert satirlar[6]["secilebilirMi"] is False

    # İçe aktarmada da aynı normalize kuralı geçerlidir: '  MARKET   FİS  ' -> 409 ve rollback
    red_edilen = client.post(
        "/csv/ice-aktar",
        headers=ust,
        json={
            "hesapId": hesap_id,
            "satirlar": [
                {
                    "satirNo": 1,
                    "tarih": "2026-12-12",
                    "tur": "gider",
                    "tutarKurus": 5_000,
                    "kategoriId": gider_kat_id,
                    "aciklama": "Taksi",
                },
                {
                    "satirNo": 3,
                    "tarih": "2026-12-12",
                    "tur": "gider",
                    "tutarKurus": 12_000,
                    "kategoriId": gider_kat_id,
                    "aciklama": "  MARKET   FİS  ",
                },
            ],
        },
    )
    assert red_edilen.status_code == 409

    with test_db_session_fabrikasi() as db:
        assert (
            db.scalar(
                select(func.count())
                .select_from(IslemDB)
                .where(IslemDB.kaynak == "csv")
            )
            == 0
        )

    # Farklı açıklamalı gerçek işlemler başarıyla atomik aktarılır
    basarili = client.post(
        "/csv/ice-aktar",
        headers=ust,
        json={
            "hesapId": hesap_id,
            "satirlar": [
                {
                    "satirNo": 1,
                    "tarih": "2026-12-12",
                    "tur": "gider",
                    "tutarKurus": 5_000,
                    "kategoriId": gider_kat_id,
                    "aciklama": "Taksi",
                },
                {
                    "satirNo": 2,
                    "tarih": "2026-12-12",
                    "tur": "gider",
                    "tutarKurus": 5_000,
                    "kategoriId": gider_kat_id,
                    "aciklama": "Kitap",
                },
            ],
        },
    )
    assert basarili.status_code == 201
    assert basarili.json()["eklenenAdet"] == 2
