"""E1 güvenlik sertleştirme, hız sınırı, başlıklar, JSON günlükleme, profil silme ve IDOR testleri."""

import io
import json
import logging

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.ara_katmanlar import _JSON_HANDLER_ISARETI, gunluklemeyi_yapilandir
from app.ayarlar import get_ayarlar
from app.hiz_siniri import GirisHizSinirlayici, giris_hiz_sinirlayici
from app.main import app
from app.orm_modeller import (
    ButceDB,
    HesapDB,
    IslemDB,
    KategoriDB,
    KrediEkstresiDB,
    KullaniciDB,
    TekrarlayanDonemKaydiDB,
    TekrarlayanIslemDB,
)
from app.rotalar import profil as profil_rotasi
from app.servisler.csv_servisi import AZAMI_CSV_BOYUT_BAYT

ZORUNLU_GUVENLIK_BASLIKLARI = {
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "no-referrer",
}


def _basliklari_dogrula(yanit, *, hsts_bekle: bool = False) -> None:
    for ad, beklenen in ZORUNLU_GUVENLIK_BASLIKLARI.items():
        assert yanit.headers.get(ad) == beklenen
    assert "content-security-policy" in yanit.headers
    if hsts_bekle:
        assert "strict-transport-security" in yanit.headers
    else:
        assert "strict-transport-security" not in yanit.headers


def test_giris_hiz_siniri_429_retry_after_ve_basarili_sifirlama(
    client, tohum_kullanicilar
):
    for _ in range(5):
        hatali = client.post(
            "/auth/token",
            data={"username": "ayse_test", "password": "yanlis-sifre"},
        )
        assert hatali.status_code == 401
        _basliklari_dogrula(hatali)

    engelli = client.post(
        "/auth/token",
        data={"username": "ayse_test", "password": "ayse1234"},
    )
    assert engelli.status_code == 429
    assert int(engelli.headers["Retry-After"]) >= 1
    _basliklari_dogrula(engelli)

    # Başarılı giriş başka bir kullanıcıda sayacı etkilemez ve kendi sayacını temizler.
    mehmet_ok = client.post(
        "/auth/token",
        data={"username": "mehmet_test", "password": "mehmet12"},
    )
    assert mehmet_ok.status_code == 200
    assert tohum_kullanicilar is not None


def test_hiz_sinirlayici_sinirli_bellek_lru_politikasi():
    sinirlayici = GirisHizSinirlayici(azami_anahtar=5)
    for i in range(20):
        sinirlayici.basarisiz_kaydet(
            f"10.0.0.{i}",
            f"kullanici_{i}",
            pencere_saniye=60,
            simdi=100.0 + i,
        )
    assert sinirlayici.anahtar_sayisi <= 5


def test_guvenlik_basliklari_basarili_hata_ve_hsts_ayari(
    client, kullanici_token, yonetici_token, monkeypatch
):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    yon_ust = {"Authorization": f"Bearer {yonetici_token}"}

    # 200, 401, 403, 404 yanıtlarında temel güvenlik başlıkları bulunur, HSTS varsayılan kapalıdır.
    _basliklari_dogrula(client.get("/"))
    _basliklari_dogrula(client.get("/profil"))
    _basliklari_dogrula(client.get("/hesaplar", headers=yon_ust))
    _basliklari_dogrula(client.get("/hesaplar/999999", headers=ust))

    # HSTS_ETKIN=true olduğunda Strict-Transport-Security eklenir.
    monkeypatch.setenv("HSTS_ETKIN", "true")
    get_ayarlar.cache_clear()
    try:
        yanit = client.get("/")
        assert yanit.status_code == 200
        _basliklari_dogrula(yanit, hsts_bekle=True)
    finally:
        monkeypatch.delenv("HSTS_ETKIN", raising=False)
        get_ayarlar.cache_clear()


def test_govde_boyutu_siniri_ve_csv_2mb_uyumu(client, kullanici_token):
    ust = {"Authorization": f"Bearer {kullanici_token}"}
    hesap_id = client.get("/hesaplar", headers=ust).json()[0]["id"]
    gider_kat_id = client.get("/kategoriler?tur=gider", headers=ust).json()[0]["id"]

    # Normal JSON uç noktasında 1 MB üstü gövde 413 döner ve güvenlik başlıklarını içerir.
    buyuk_json = b'{"ad":"' + (b"A" * 1_050_000) + b'","tur":"nakit","acilisKurus":0}'
    json_red = client.post(
        "/hesaplar",
        headers={**ust, "Content-Type": "application/json"},
        content=buyuk_json,
    )
    assert json_red.status_code == 413
    _basliklari_dogrula(json_red)

    # /csv/onizle uç noktasında 1.2 MB geçerli CSV, genel 1 MB sınırına takılmaz (200).
    satir_govde = "2026-12-10,10.00," + ("x" * 1100) + "\n"
    csv_1_2mb = ("Tarih,Tutar,Aciklama\n" + (satir_govde * 1000)).encode("utf-8")
    assert 1_050_000 < len(csv_1_2mb) < AZAMI_CSV_BOYUT_BAYT

    csv_ok = client.post(
        "/csv/onizle",
        headers=ust,
        files={"dosya": ("buyuk_gecerli.csv", csv_1_2mb, "text/csv")},
        data={
            "hesapId": str(hesap_id),
            "tarihSutunu": "Tarih",
            "tutarSutunu": "Tutar",
            "aciklamaSutunu": "Aciklama",
            "varsayilanGiderKategoriId": str(gider_kat_id),
        },
    )
    # 1000 satır açıklama 255 karaktere kırpılarak kabul edilir (413 olmaz).
    assert csv_ok.status_code == 200
    _basliklari_dogrula(csv_ok)

    # 2 MB üstü CSV ise 413 ile reddedilir.
    csv_2mb_ustu = b"Tarih,Tutar,Aciklama\n" + (b"y" * (AZAMI_CSV_BOYUT_BAYT + 100))
    csv_red = client.post(
        "/csv/onizle",
        headers=ust,
        files={"dosya": ("cok_buyuk.csv", csv_2mb_ustu, "text/csv")},
        data={
            "hesapId": str(hesap_id),
            "tarihSutunu": "Tarih",
            "tutarSutunu": "Tutar",
            "aciklamaSutunu": "Aciklama",
            "varsayilanGiderKategoriId": str(gider_kat_id),
        },
    )
    assert csv_red.status_code == 413
    _basliklari_dogrula(csv_red)


def test_genel_500_maskeleme_ve_json_gunlukte_gizli_veri_yok(
    client, kullanici_token, monkeypatch
):
    erisim = logging.getLogger("butce.erisim")
    json_isleyici = next(
        h for h in erisim.handlers if getattr(h, _JSON_HANDLER_ISARETI, False)
    )
    tampon = io.StringIO()
    eski_akis = json_isleyici.setStream(tampon)

    gizli_sifre = "CokGizliParola987!"
    gizli_sorgu = "gizliTokenParam=asla_loglanmamali"

    try:
        giris = client.post(
            "/auth/token",
            data={"username": "ayse_test", "password": gizli_sifre},
        )
        assert giris.status_code == 401

        ok_yanit = client.get(
            f"/hesaplar?{gizli_sorgu}",
            headers={"Authorization": f"Bearer {kullanici_token}"},
        )
        assert ok_yanit.status_code == 200

        # Geçici 500 hatası ürettir ve teknik ayrıntının yanıta veya günlüğe sızmadığını doğrula.
        def _patlayan_profil(_db, _kullanici):
            raise RuntimeError("gizli_db_parolasi_123 SELECT * FROM gizli_tablo")

        monkeypatch.setattr(profil_rotasi, "_profil_ciktisi_olustur", _patlayan_profil)
        with TestClient(app, raise_server_exceptions=False) as hata_istemcisi:
            yanit_500 = hata_istemcisi.get(
                "/profil",
                headers={"Authorization": f"Bearer {kullanici_token}"},
            )
    finally:
        json_isleyici.setStream(eski_akis)

    assert yanit_500.status_code == 500
    assert "gizli_db_parolasi_123" not in yanit_500.text
    assert "SELECT" not in yanit_500.text
    assert "Traceback" not in yanit_500.text
    _basliklari_dogrula(yanit_500)

    erisim_kayitlari = [s for s in tampon.getvalue().splitlines() if s.strip()]
    assert len(erisim_kayitlari) == 3
    for ham_satir in erisim_kayitlari:
        veri = json.loads(ham_satir)
        assert {"zaman", "olay", "metot", "yol", "durum_kodu", "sure_ms"} <= set(
            veri.keys()
        )
        assert gizli_sifre not in ham_satir
        assert kullanici_token not in ham_satir
        assert "Authorization" not in ham_satir
        assert "asla_loglanmamali" not in ham_satir
        assert get_ayarlar().secret_key not in ham_satir
        assert "gizli_db_parolasi_123" not in ham_satir


def test_e1_profil_silme_tam_kapsam_izolasyon_ve_finans_hesabi_arsiv_korumasi(
    client, test_db_session_fabrikasi, kullanici_token, ikinci_kullanici_token
):
    ayse_ust = {"Authorization": f"Bearer {kullanici_token}"}
    mehmet_ust = {"Authorization": f"Bearer {ikinci_kullanici_token}"}

    # Ayşe'ye tüm finansal tablolarda veri oluştur
    ayse_nakit = client.get("/hesaplar", headers=ayse_ust).json()[0]["id"]
    ayse_arsiv_hesap = client.post(
        "/hesaplar",
        headers=ayse_ust,
        json={"ad": "Arsivli Hesap", "tur": "banka", "acilisKurus": 50_000},
    ).json()["id"]
    assert client.delete(f"/hesaplar/{ayse_arsiv_hesap}", headers=ayse_ust).status_code == 200
    ayse_kredi = client.post(
        "/hesaplar",
        headers=ayse_ust,
        json={
            "ad": "Ayse Kart",
            "tur": "kredi",
            "acilisKurus": 100_000,
            "krediLimitiKurus": 500_000,
        },
    ).json()["id"]
    ayse_kat = client.post(
        "/kategoriler",
        headers=ayse_ust,
        json={"ad": "Ayse Ozel Gider", "tur": "gider"},
    ).json()["id"]
    assert (
        client.post(
            "/islemler",
            headers=ayse_ust,
            json={
                "hesapId": ayse_nakit,
                "kategoriId": ayse_kat,
                "tutarKurus": 20_000,
                "tarih": "2026-12-10",
                "aciklama": "Ayse islem",
            },
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/butceler",
            headers=ayse_ust,
            json={"kategoriId": ayse_kat, "ay": "2026-12", "sinirKurus": 100_000},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/kredi-ekstreleri",
            headers=ayse_ust,
            json={
                "krediHesapId": ayse_kredi,
                "donem": "2026-11",
                "ekstreBorcuKurus": 100_000,
                "asgariOdemeKurus": 20_000,
                "sonOdemeTarihi": "2026-11-25",
                "aylikFaizOraniBp": 300,
            },
        ).status_code
        == 201
    )
    ayse_sablon = client.post(
        "/tekrarlayan-islemler",
        headers=ayse_ust,
        json={
            "hesapId": ayse_nakit,
            "kategoriId": ayse_kat,
            "tutarKurus": 10_000,
            "aciklama": "Ayse tekrar",
            "baslangicTarihi": "2026-11-05",
        },
    ).json()["id"]
    assert (
        client.post(
            f"/tekrarlayan-islemler/{ayse_sablon}/atla",
            headers=ayse_ust,
            json={"donem": "2026-11"},
        ).status_code
        == 200
    )

    # Mehmet'e ayrı veri oluştur
    mehmet_hesap = client.post(
        "/hesaplar",
        headers=mehmet_ust,
        json={"ad": "Mehmet Banka", "tur": "banka", "acilisKurus": 200_000},
    ).json()["id"]
    mehmet_kat = client.post(
        "/kategoriler",
        headers=mehmet_ust,
        json={"ad": "Mehmet Ozel", "tur": "gider"},
    ).json()["id"]
    assert (
        client.post(
            "/islemler",
            headers=mehmet_ust,
            json={
                "hesapId": mehmet_hesap,
                "kategoriId": mehmet_kat,
                "tutarKurus": 15_000,
                "tarih": "2026-12-11",
                "aciklama": "Mehmet islem",
            },
        ).status_code
        == 201
    )

    # Ayşe profilini siler
    assert client.delete("/profil", headers=ayse_ust).status_code == 204
    assert client.get("/profil", headers=ayse_ust).status_code == 401

    with test_db_session_fabrikasi() as db:
        ayse_k = db.execute(
            select(KullaniciDB).where(KullaniciDB.kullanici_adi == "ayse_test")
        ).scalar_one_or_none()
        mehmet_k = db.execute(
            select(KullaniciDB).where(KullaniciDB.kullanici_adi == "mehmet_test")
        ).scalar_one()
        assert ayse_k is None

        # Yalnızca Mehmet'in kayıtları ve varsayılan kategoriler kalmalıdır.
        assert db.scalar(select(func.count()).select_from(HesapDB)) == 1
        assert db.scalar(select(func.count()).select_from(IslemDB)) == 1
        assert db.scalar(select(func.count()).select_from(ButceDB)) == 0
        assert db.scalar(select(func.count()).select_from(KrediEkstresiDB)) == 0
        assert db.scalar(select(func.count()).select_from(TekrarlayanIslemDB)) == 0
        assert db.scalar(select(func.count()).select_from(TekrarlayanDonemKaydiDB)) == 0
        assert (
            db.scalar(
                select(func.count())
                .select_from(KategoriDB)
                .where(KategoriDB.kullanici_id.is_(None))
            )
            >= 1
        )
        assert (
            db.scalar(
                select(func.count())
                .select_from(KategoriDB)
                .where(KategoriDB.kullanici_id == mehmet_k.id)
            )
            == 1
        )

    # Finans hesabı silme kuralı hâlâ 30 günlük arşiv olarak çalışmalıdır (kalıcı silme değil).
    arsiv_sonuc = client.delete(f"/hesaplar/{mehmet_hesap}", headers=mehmet_ust)
    assert arsiv_sonuc.status_code == 200
    assert arsiv_sonuc.json()["arsivlendiMi"] is True
    assert arsiv_sonuc.json()["kaliciSilmeZamani"] is not None


def test_tam_idor_ve_rol_yetki_matrisi(
    client, kullanici_token, ikinci_kullanici_token, yonetici_token
):
    ayse_ust = {"Authorization": f"Bearer {kullanici_token}"}
    mehmet_ust = {"Authorization": f"Bearer {ikinci_kullanici_token}"}
    yon_ust = {"Authorization": f"Bearer {yonetici_token}"}

    # 1) Tüm kullanıcı uç noktalarında kimliksiz -> 401, yönetici -> 403
    kullanici_get_yollari = [
        "/hesaplar",
        "/hesaplar/ozet",
        "/kategoriler",
        "/butceler?ay=2026-12",
        "/islemler",
        "/kredi-ekstreleri",
        "/raporlar/aylik-kategoriler?ay=2026-12",
        "/raporlar/genel-bakis?ay=2026-12",
        "/csv/disa-aktar",
        "/tekrarlayan-islemler",
        "/tekrarlayan-islemler/vadesi-gelenler",
    ]
    for yol in kullanici_get_yollari:
        assert client.get(yol).status_code == 401, yol
        assert client.get(yol, headers=yon_ust).status_code == 403, yol

    # 2) Yönetici uç noktalarında kimliksiz -> 401, standart kullanıcı -> 403, yönetici -> 200
    for yol in ("/yonetim/kategoriler", "/yonetim/ozet"):
        assert client.get(yol).status_code == 401, yol
        assert client.get(yol, headers=ayse_ust).status_code == 403, yol
        assert client.get(yol, headers=yon_ust).status_code == 200, yol

    # 3) Ayşe kaynaklarını oluştur ve Mehmet'in tüm IDOR girişimlerinin 404 döndüğünü doğrula
    ayse_hesap = client.get("/hesaplar", headers=ayse_ust).json()[0]["id"]
    ayse_kredi = client.post(
        "/hesaplar",
        headers=ayse_ust,
        json={"ad": "IDOR Kart", "tur": "kredi", "acilisKurus": 50_000},
    ).json()["id"]
    ayse_kat = client.post(
        "/kategoriler",
        headers=ayse_ust,
        json={"ad": "IDOR Kat", "tur": "gider"},
    ).json()["id"]
    ayse_butce = client.post(
        "/butceler",
        headers=ayse_ust,
        json={"kategoriId": ayse_kat, "ay": "2026-12", "sinirKurus": 80_000},
    ).json()["id"]
    ayse_islem = client.post(
        "/islemler",
        headers=ayse_ust,
        json={
            "hesapId": ayse_hesap,
            "kategoriId": ayse_kat,
            "tutarKurus": 10_000,
            "tarih": "2026-12-10",
            "aciklama": "Ayse ozel islem",
        },
    ).json()["id"]
    ayse_ekstre = client.post(
        "/kredi-ekstreleri",
        headers=ayse_ust,
        json={
            "krediHesapId": ayse_kredi,
            "donem": "2026-11",
            "ekstreBorcuKurus": 50_000,
            "asgariOdemeKurus": 10_000,
            "sonOdemeTarihi": "2026-11-25",
            "aylikFaizOraniBp": 200,
        },
    ).json()["id"]
    ayse_sablon = client.post(
        "/tekrarlayan-islemler",
        headers=ayse_ust,
        json={
            "hesapId": ayse_hesap,
            "kategoriId": ayse_kat,
            "tutarKurus": 10_000,
            "aciklama": "Ayse ozel sablon",
            "baslangicTarihi": "2026-11-05",
        },
    ).json()["id"]

    # Mehmet'in liste uç noktaları Ayşe'nin kayıtlarını asla içermemeli
    assert client.get("/hesaplar", headers=mehmet_ust).json() == []
    assert client.get("/islemler", headers=mehmet_ust).json() == []
    assert client.get("/butceler?ay=2026-12", headers=mehmet_ust).json() == []
    assert client.get("/kredi-ekstreleri", headers=mehmet_ust).json() == []
    assert client.get("/tekrarlayan-islemler", headers=mehmet_ust).json() == []
    assert "Ayse ozel islem" not in client.get("/csv/disa-aktar", headers=mehmet_ust).text

    # IDOR tekil kaynak erişimleri -> 404
    assert client.get(f"/hesaplar/{ayse_hesap}", headers=mehmet_ust).status_code == 404
    assert client.get(f"/hesaplar/{ayse_hesap}/islemler", headers=mehmet_ust).status_code == 404
    assert client.delete(f"/hesaplar/{ayse_hesap}", headers=mehmet_ust).status_code == 404
    assert client.get(f"/kategoriler/{ayse_kat}/bagli-kayitlar", headers=mehmet_ust).status_code == 404
    assert client.delete(f"/kategoriler/{ayse_kat}", headers=mehmet_ust).status_code == 404
    assert client.delete(f"/butceler/{ayse_butce}", headers=mehmet_ust).status_code == 404
    assert client.get(f"/islemler/{ayse_islem}", headers=mehmet_ust).status_code == 404
    assert client.delete(f"/islemler/{ayse_islem}", headers=mehmet_ust).status_code == 404
    assert client.get(f"/kredi-ekstreleri/{ayse_ekstre}", headers=mehmet_ust).status_code == 404
    assert (
        client.post(
            f"/kredi-ekstreleri/{ayse_ekstre}/faiz-uygula", headers=mehmet_ust
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/tekrarlayan-islemler/{ayse_sablon}/onayla",
            headers=mehmet_ust,
            json={"donem": "2026-11"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/tekrarlayan-islemler/{ayse_sablon}/atla",
            headers=mehmet_ust,
            json={"donem": "2026-11"},
        ).status_code
        == 404
    )
    assert (
        client.delete(f"/tekrarlayan-islemler/{ayse_sablon}", headers=mehmet_ust).status_code
        == 404
    )
    assert (
        client.post(
            "/csv/ice-aktar",
            headers=mehmet_ust,
            json={
                "hesapId": ayse_hesap,
                "satirlar": [
                    {
                        "satirNo": 1,
                        "tarih": "2026-12-10",
                        "tur": "gider",
                        "tutarKurus": 1000,
                        "kategoriId": ayse_kat,
                        "aciklama": "IDOR CSV",
                    }
                ],
            },
        ).status_code
        == 404
    )

    # Yönetici özeti yalnızca anonim sayısal alanlar döner
    ozet = client.get("/yonetim/ozet", headers=yon_ust).json()
    assert set(ozet.keys()) == {
        "toplamKullaniciSayisi",
        "standartKullaniciSayisi",
        "yoneticiSayisi",
        "varsayilanKategoriSayisi",
        "toplamHesapSayisi",
        "toplamIslemSayisi",
    }


def test_baslangic_gunlukleme_yapilandirmasi_tekil_ve_uvicorn_access_kapali(
    test_db_session_fabrikasi,
):
    # Tekrarlanan yapılandırma çağrıları ve art arda başlangıçlar işleyici çoğaltmamalı.
    gunluklemeyi_yapilandir()
    gunluklemeyi_yapilandir()

    erisim = logging.getLogger("butce.erisim")
    assert erisim.level == logging.INFO
    assert erisim.propagate is False

    uvicorn_erisim = logging.getLogger("uvicorn.access")
    assert uvicorn_erisim.disabled is True
    assert uvicorn_erisim.propagate is False

    onceki_fabrika = getattr(app.state, "session_fabrikasi", None)
    app.state.session_fabrikasi = test_db_session_fabrikasi
    try:
        with TestClient(app) as istemci_1:
            assert istemci_1.get("/").status_code == 200

        json_isleyiciler = [
            h for h in erisim.handlers if getattr(h, _JSON_HANDLER_ISARETI, False)
        ]
        assert len(json_isleyiciler) == 1

        tampon = io.StringIO()
        ust_kayitlar: list[logging.LogRecord] = []

        class _KayitToplayici(logging.Handler):
            def emit(self, record: logging.LogRecord) -> None:
                ust_kayitlar.append(record)

        kok_isleyici = _KayitToplayici(level=logging.INFO)
        kok_gunluk = logging.getLogger()
        eski_akis = json_isleyiciler[0].setStream(tampon)
        kok_gunluk.addHandler(kok_isleyici)
        try:
            with TestClient(app) as istemci_2:
                assert istemci_2.get("/?gizliToken=abc123").status_code == 200
            # Simüle edilen uvicorn.access sorgu parametreli kaydı devre dışı kalmalı.
            uvicorn_erisim.info(
                '127.0.0.1:1234 - "GET /hesaplar?gizliToken=uvicorn_sizinti HTTP/1.1" 200'
            )
        finally:
            kok_gunluk.removeHandler(kok_isleyici)
            json_isleyiciler[0].setStream(eski_akis)
    finally:
        app.state.session_fabrikasi = onceki_fabrika

    satirlar = [s for s in tampon.getvalue().splitlines() if s.strip()]
    assert len(satirlar) == 1
    kayit = json.loads(satirlar[0])
    assert kayit["metot"] == "GET"
    assert kayit["yol"] == "/"
    assert kayit["durum_kodu"] == 200
    assert "abc123" not in tampon.getvalue()
    assert "gizliToken" not in tampon.getvalue()

    # propagate=False sayesinde kök günlükleyiciye çift kayıt yayılmamalı.
    assert [
        r for r in ust_kayitlar if r.name in ("butce.erisim", "uvicorn.access")
    ] == []
    assert "uvicorn_sizinti" not in tampon.getvalue()


def test_guvenilir_nginx_vekilinde_gercek_istemci_ip_ayrimi(
    client, tohum_kullanicilar
):
    """Sabit Nginx IP'si arkasındaki farklı istemciler hız sınırında tek IP sayılmaz."""
    assert client is not None and tohum_kullanicilar is not None
    gunluklemeyi_yapilandir()
    erisim = logging.getLogger("butce.erisim")
    json_isleyici = next(
        h for h in erisim.handlers if getattr(h, _JSON_HANDLER_ISARETI, False)
    )
    tampon = io.StringIO()
    sarmalanmis = ProxyHeadersMiddleware(app, trusted_hosts="172.30.0.10")
    giris_hiz_sinirlayici.sifirla()
    eski_akis = json_isleyici.setStream(tampon)
    try:
        with TestClient(sarmalanmis, client=("172.30.0.10", 54321)) as nginx_istemcisi:
            # 1. İstemci (203.0.113.10) ayse_test için 5 hatalı deneme -> 6.'da 429.
            for _ in range(5):
                yanit = nginx_istemcisi.post(
                    "/auth/token",
                    data={"username": "ayse_test", "password": "yanlis-sifre"},
                    headers={"X-Forwarded-For": "203.0.113.10"},
                )
                assert yanit.status_code == 401
            assert (
                nginx_istemcisi.post(
                    "/auth/token",
                    data={"username": "ayse_test", "password": "ayse1234"},
                    headers={"X-Forwarded-For": "203.0.113.10"},
                ).status_code
                == 429
            )

            # IP-geneli limiti (20) 203.0.113.10 üzerinden doldur.
            for i in range(15):
                assert (
                    nginx_istemcisi.post(
                        "/auth/token",
                        data={"username": f"yok_{i}", "password": "yanlis-sifre"},
                        headers={"X-Forwarded-For": "203.0.113.10"},
                    ).status_code
                    == 401
                )
            assert (
                nginx_istemcisi.post(
                    "/auth/token",
                    data={"username": "mehmet_test", "password": "mehmet12"},
                    headers={"X-Forwarded-For": "203.0.113.10"},
                ).status_code
                == 429
            )

            # 2. Farklı gerçek istemci (203.0.113.20) aynı Nginx IP'sinden geldiği halde engellenmez.
            ayse_ok = nginx_istemcisi.post(
                "/auth/token",
                data={"username": "ayse_test", "password": "ayse1234"},
                headers={"X-Forwarded-For": "203.0.113.20"},
            )
            assert ayse_ok.status_code == 200
            mehmet_ok = nginx_istemcisi.post(
                "/auth/token",
                data={"username": "mehmet_test", "password": "mehmet12"},
                headers={"X-Forwarded-For": "203.0.113.20"},
            )
            assert mehmet_ok.status_code == 200
    finally:
        json_isleyici.setStream(eski_akis)
        giris_hiz_sinirlayici.sifirla()

    log_kayitlari = [
        json.loads(satir)
        for satir in tampon.getvalue().splitlines()
        if satir.strip()
    ]
    ipler = {kayit["istemci_ip"] for kayit in log_kayitlari}
    assert "203.0.113.10" in ipler
    assert "203.0.113.20" in ipler
    assert "172.30.0.10" not in ipler


def test_guvenilmeyen_istemciden_sahte_x_forwarded_for_yoksayilir(
    client, tohum_kullanicilar
):
    """Güvenilir listede olmayan kaynaktan gelen sahte IP başlıkları hız sınırını aşamaz."""
    assert client is not None and tohum_kullanicilar is not None
    gunluklemeyi_yapilandir()
    erisim = logging.getLogger("butce.erisim")
    json_isleyici = next(
        h for h in erisim.handlers if getattr(h, _JSON_HANDLER_ISARETI, False)
    )
    tampon = io.StringIO()
    sarmalanmis = ProxyHeadersMiddleware(app, trusted_hosts="172.30.0.10")
    giris_hiz_sinirlayici.sifirla()
    eski_akis = json_isleyici.setStream(tampon)
    try:
        with TestClient(sarmalanmis, client=("198.51.100.7", 54321)) as dis_istemci:
            for i in range(5):
                yanit = dis_istemci.post(
                    "/auth/token",
                    data={"username": "ayse_test", "password": "yanlis-sifre"},
                    headers={"X-Forwarded-For": f"10.0.0.{i + 1}"},
                )
                assert yanit.status_code == 401
            engelli = dis_istemci.post(
                "/auth/token",
                data={"username": "ayse_test", "password": "ayse1234"},
                headers={"X-Forwarded-For": "10.0.0.99"},
            )
            assert engelli.status_code == 429
    finally:
        json_isleyici.setStream(eski_akis)
        giris_hiz_sinirlayici.sifirla()

    log_kayitlari = [
        json.loads(satir)
        for satir in tampon.getvalue().splitlines()
        if satir.strip()
    ]
    assert len(log_kayitlari) == 6
    assert {kayit["istemci_ip"] for kayit in log_kayitlari} == {"198.51.100.7"}
