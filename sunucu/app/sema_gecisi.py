"""Mevcut SQLite veritabanı şemasını veri kaybı olmadan sadeleştiren geçiş aracı.

Önceki sürümden gelen veritabanlarında:
1. `hesaplar` ve `kategoriler` tablolarındaki 30 günlük arşiv sütunları ile
   `kredi_limiti_kurus` alanı kaldırılır; arşivli kayıt varsa sessizce
   aktifleştirilmez ve açık `arsivli_kayitlari_aktifle=True` onayı istenir.
2. Kişisel kategorilerde arşiv kaynaklı `(kullanici_id, ad, tur)` ad çakışması
   varsa arşivli kaydın adı benzersiz `"{ad} (Eski)"` / `"{ad} (Eski #{id})"`
   biçimine alınarak veri kaybı önlenir.
3. `islemler` tablosundaki eski `kredi_faizi` kayıtları tutar, tarih, hesap ve
   rapor toplamı korunarak `tur = 'gider'` (`kaynak = 'elle'`) yapılır; varsa
   varsayılan `("Kredi Faizi", "gider")` kategorisine bağlanır. Eski
   `kredi_odemesi` satırları salt-okunur geçmiş olarak (`karsi_hesap_id` ile)
   aynen korunur.
4. `asgari_alti_uyari`, `eksi_bakiye_uyari`, `kredi_ekstre_id` sütunları ve
   `ux_islemler_kredi_faiz_ekstre` indeksi kaldırılır; eski `kredi_ekstreleri`
   tablosu veri kaybını önlemek için `DROP TABLE` edilmeden korunur.
"""

import shutil
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.engine import Engine


def _tablo_sutunlari(imlec, tablo_adi: str) -> list[tuple]:
    imlec.execute(f"PRAGMA table_info({tablo_adi})")
    return imlec.fetchall()


def _benzersiz_kategori_adi_uret(
    ad: str, kat_id: int, kullanilan_adlar: set[str]
) -> str:
    aday = f"{ad} (Eski)"
    if aday not in kullanilan_adlar:
        return aday
    aday_id = f"{ad} (Eski #{kat_id})"
    if aday_id not in kullanilan_adlar:
        return aday_id
    sayac = 2
    while f"{ad} (Eski #{kat_id}-{sayac})" in kullanilan_adlar:
        sayac += 1
    return f"{ad} (Eski #{kat_id}-{sayac})"


def _sqlite_yedegi_al(engine_nesnesi: Engine) -> str | None:
    """Disk tabanlı SQLite dosyası için geçiş öncesi zaman damgalı yedek kopya üretir."""
    url_metin = str(engine_nesnesi.url)
    if not url_metin.startswith("sqlite:///") or ":memory:" in url_metin:
        return None
    db_adi = engine_nesnesi.url.database
    if not db_adi:
        return None
    db_yolu = Path(db_adi)
    if not db_yolu.exists() or not db_yolu.is_file():
        return None
    zaman = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    yedek_yolu = db_yolu.with_name(f"{db_yolu.name}.yedek_{zaman}")
    shutil.copy2(db_yolu, yedek_yolu)
    return str(yedek_yolu)


def _gecis_gereksinimi_analiz_et(imlec) -> dict[str, int | bool]:
    hesap_sutunlari = {s[1] for s in _tablo_sutunlari(imlec, "hesaplar")}
    kat_sutunlari = {s[1] for s in _tablo_sutunlari(imlec, "kategoriler")}
    islem_sutunlari = {s[1] for s in _tablo_sutunlari(imlec, "islemler")}
    tekrar_sutunlari = {s[1] for s in _tablo_sutunlari(imlec, "tekrarlayan_islemler")}

    imlec.execute("PRAGMA index_list(islemler)")
    islem_indeksleri = {s[1] for s in imlec.fetchall()} if islem_sutunlari else set()
    imlec.execute("PRAGMA index_list(kategoriler)")
    kat_indeksleri = {s[1] for s in imlec.fetchall()} if kat_sutunlari else set()

    eski_faiz_sayisi = 0
    if islem_sutunlari:
        eski_faiz_sayisi = int(
            imlec.execute(
                "SELECT COUNT(*) FROM islemler WHERE tur = 'kredi_faizi'"
            ).fetchone()[0]
        )

    arsivli_hesap = 0
    if "arsivlendi_mi" in hesap_sutunlari:
        arsivli_hesap = int(
            imlec.execute(
                "SELECT COUNT(*) FROM hesaplar WHERE arsivlendi_mi = 1"
            ).fetchone()[0]
        )

    arsivli_kategori = 0
    if "arsivlendi_mi" in kat_sutunlari:
        arsivli_kategori = int(
            imlec.execute(
                "SELECT COUNT(*) FROM kategoriler WHERE arsivlendi_mi = 1"
            ).fetchone()[0]
        )

    hesap_gecis = bool(
        hesap_sutunlari
        and (
            "arsivlendi_mi" in hesap_sutunlari
            or "arsivlenme_zamani" in hesap_sutunlari
            or "kalici_silme_zamani" in hesap_sutunlari
            or "kredi_limiti_kurus" in hesap_sutunlari
        )
    )
    kat_gecis = bool(
        kat_sutunlari
        and (
            "arsivlendi_mi" in kat_sutunlari
            or "arsivlenme_zamani" in kat_sutunlari
            or "kalici_silme_zamani" in kat_sutunlari
            or "ux_kategoriler_kullanici_aktif_ad_tur" in kat_indeksleri
            or "ux_kategoriler_kullanici_ad_tur" not in kat_indeksleri
        )
    )
    islem_gecis = bool(
        islem_sutunlari
        and (
            "asgari_alti_uyari" in islem_sutunlari
            or "eksi_bakiye_uyari" in islem_sutunlari
            or "kredi_ekstre_id" in islem_sutunlari
            or "kategori_adi_anlik" not in islem_sutunlari
            or "hesap_adi_anlik" not in islem_sutunlari
            or "ux_islemler_kredi_faiz_ekstre" in islem_indeksleri
            or eski_faiz_sayisi > 0
        )
    )
    tekrar_eksik_hesap = bool(
        tekrar_sutunlari and "hesap_adi_anlik" not in tekrar_sutunlari
    )
    tekrar_eksik_otomatik = bool(
        tekrar_sutunlari and "otomatik_olustur" not in tekrar_sutunlari
    )
    tekrar_gecis = tekrar_eksik_hesap or tekrar_eksik_otomatik

    return {
        "hesap_gecis": hesap_gecis,
        "kat_gecis": kat_gecis,
        "islem_gecis": islem_gecis,
        "tekrar_gecis": tekrar_gecis,
        "tekrar_eksik_hesap": tekrar_eksik_hesap,
        "tekrar_eksik_otomatik": tekrar_eksik_otomatik,
        "arsivli_hesap": arsivli_hesap,
        "arsivli_kategori": arsivli_kategori,
        "eski_faiz_sayisi": eski_faiz_sayisi,
    }


def _hesaplar_gecir(imlec) -> int:
    hesap_sutunlari = {s[1] for s in _tablo_sutunlari(imlec, "hesaplar")}
    aktiflestirilen = 0
    if "arsivlendi_mi" in hesap_sutunlari:
        aktiflestirilen = int(
            imlec.execute(
                "SELECT COUNT(*) FROM hesaplar WHERE arsivlendi_mi = 1"
            ).fetchone()[0]
        )

    imlec.execute(
        """
        CREATE TABLE hesaplar_gecis (
            id INTEGER NOT NULL PRIMARY KEY,
            kullanici_id INTEGER NOT NULL,
            ad VARCHAR(100) NOT NULL,
            tur VARCHAR(20) NOT NULL,
            acilis_kurus INTEGER NOT NULL,
            olusturma_zamani VARCHAR(40) NOT NULL,
            FOREIGN KEY(kullanici_id) REFERENCES kullanicilar (id) ON DELETE CASCADE
        )
        """
    )
    imlec.execute(
        """
        INSERT INTO hesaplar_gecis (
            id, kullanici_id, ad, tur, acilis_kurus, olusturma_zamani
        )
        SELECT id, kullanici_id, ad, tur, acilis_kurus, olusturma_zamani
        FROM hesaplar
        """
    )
    imlec.execute("DROP TABLE hesaplar")
    imlec.execute("ALTER TABLE hesaplar_gecis RENAME TO hesaplar")
    return aktiflestirilen


def _kategoriler_gecir(imlec) -> tuple[int, int]:
    kat_sutunlari = {s[1] for s in _tablo_sutunlari(imlec, "kategoriler")}
    arsiv_var = "arsivlendi_mi" in kat_sutunlari

    aktiflestirilen = 0
    yeniden_adlandirilan = 0
    ad_eslemesi: dict[int, str] = {}

    if arsiv_var:
        satirlar = imlec.execute(
            """
            SELECT id, kullanici_id, ad, tur, arsivlendi_mi
            FROM kategoriler
            ORDER BY arsivlendi_mi ASC, id ASC
            """
        ).fetchall()
        aktiflestirilen = sum(1 for s in satirlar if int(s[4]) == 1)

        gruplar: dict[tuple[int | None, str], set[str]] = {}
        for kat_id, kul_id, ad, tur, arsiv_mi in satirlar:
            anahtar = (kul_id, tur)
            kullanilan = gruplar.setdefault(anahtar, set())
            if ad in kullanilan:
                yeni_ad = _benzersiz_kategori_adi_uret(ad, int(kat_id), kullanilan)
                ad_eslemesi[int(kat_id)] = yeni_ad
                kullanilan.add(yeni_ad)
                yeniden_adlandirilan += 1
            else:
                kullanilan.add(ad)

    imlec.execute(
        """
        CREATE TABLE kategoriler_gecis (
            id INTEGER NOT NULL PRIMARY KEY,
            kullanici_id INTEGER,
            ad VARCHAR(80) NOT NULL,
            tur VARCHAR(20) NOT NULL,
            olusturma_zamani VARCHAR(40) NOT NULL,
            FOREIGN KEY(kullanici_id) REFERENCES kullanicilar (id) ON DELETE CASCADE
        )
        """
    )
    tum_satirlar = imlec.execute(
        "SELECT id, kullanici_id, ad, tur, olusturma_zamani FROM kategoriler"
    ).fetchall()
    for kat_id, kul_id, ad, tur, olusturma in tum_satirlar:
        son_ad = ad_eslemesi.get(int(kat_id), ad)
        imlec.execute(
            """
            INSERT INTO kategoriler_gecis (
                id, kullanici_id, ad, tur, olusturma_zamani
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (kat_id, kul_id, son_ad, tur, olusturma),
        )

    imlec.execute("DROP TABLE kategoriler")
    imlec.execute("ALTER TABLE kategoriler_gecis RENAME TO kategoriler")
    imlec.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS ux_kategoriler_varsayilan_ad_tur
        ON kategoriler (ad, tur)
        WHERE kullanici_id IS NULL
        """
    )
    imlec.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS ux_kategoriler_kullanici_ad_tur
        ON kategoriler (kullanici_id, ad, tur)
        WHERE kullanici_id IS NOT NULL
        """
    )
    return aktiflestirilen, yeniden_adlandirilan


def _islemler_gecir(imlec) -> tuple[int, int]:
    islem_sutunlari = {s[1] for s in _tablo_sutunlari(imlec, "islemler")}

    faiz_kat_satiri = imlec.execute(
        """
        SELECT id FROM kategoriler
        WHERE kullanici_id IS NULL AND ad = 'Kredi Faizi' AND tur = 'gider'
        LIMIT 1
        """
    ).fetchone()
    faiz_kategori_id = int(faiz_kat_satiri[0]) if faiz_kat_satiri is not None else None

    hesap_adi_ifade = (
        "COALESCE(i.hesap_adi_anlik, h.ad)"
        if "hesap_adi_anlik" in islem_sutunlari
        else "h.ad"
    )
    kat_adi_ifade = (
        "COALESCE(i.kategori_adi_anlik, k.ad)"
        if "kategori_adi_anlik" in islem_sutunlari
        else "k.ad"
    )
    karsi_hesap_ifade = (
        "i.karsi_hesap_id" if "karsi_hesap_id" in islem_sutunlari else "NULL"
    )

    satirlar = imlec.execute(
        f"""
        SELECT
            i.id,
            i.kullanici_id,
            i.hesap_id,
            {hesap_adi_ifade},
            {karsi_hesap_ifade},
            i.kategori_id,
            {kat_adi_ifade},
            i.tur,
            i.kaynak,
            i.tutar_kurus,
            i.tarih,
            i.aciklama,
            i.tekrarlayan_islem_id,
            i.tekrar_donemi,
            i.olusturma_zamani
        FROM islemler AS i
        LEFT JOIN hesaplar AS h ON h.id = i.hesap_id
        LEFT JOIN kategoriler AS k ON k.id = i.kategori_id
        """
    ).fetchall()

    imlec.execute(
        """
        CREATE TABLE islemler_gecis (
            id INTEGER NOT NULL PRIMARY KEY,
            kullanici_id INTEGER NOT NULL,
            hesap_id INTEGER,
            hesap_adi_anlik VARCHAR(100),
            karsi_hesap_id INTEGER,
            kategori_id INTEGER,
            kategori_adi_anlik VARCHAR(80),
            tur VARCHAR(20) NOT NULL,
            kaynak VARCHAR(20) NOT NULL,
            tutar_kurus INTEGER NOT NULL,
            tarih VARCHAR(10) NOT NULL,
            aciklama VARCHAR(255) NOT NULL,
            tekrarlayan_islem_id INTEGER,
            tekrar_donemi VARCHAR(10),
            olusturma_zamani VARCHAR(40) NOT NULL,
            CONSTRAINT ck_islemler_tutar_pozitif CHECK (tutar_kurus > 0),
            FOREIGN KEY(kullanici_id) REFERENCES kullanicilar (id) ON DELETE CASCADE,
            FOREIGN KEY(hesap_id) REFERENCES hesaplar (id) ON DELETE SET NULL,
            FOREIGN KEY(karsi_hesap_id) REFERENCES hesaplar (id) ON DELETE SET NULL,
            FOREIGN KEY(kategori_id) REFERENCES kategoriler (id) ON DELETE SET NULL,
            FOREIGN KEY(tekrarlayan_islem_id) REFERENCES tekrarlayan_islemler (id) ON DELETE SET NULL
        )
        """
    )

    donusturulen_faiz = 0
    korunan_kredi_odemesi = 0
    for s in satirlar:
        (
            islem_id,
            kul_id,
            hesap_id,
            hesap_adi_anlik,
            karsi_hesap_id,
            kategori_id,
            kategori_adi_anlik,
            tur,
            kaynak,
            tutar_kurus,
            tarih,
            aciklama,
            tekrar_id,
            tekrar_donemi,
            olusturma,
        ) = s

        yeni_tur = tur
        yeni_kaynak = kaynak
        yeni_kat_id = kategori_id
        yeni_kat_ad = kategori_adi_anlik

        if tur == "kredi_faizi":
            # Geçmiş dönem faizi tutar, tarih ve hesap etkisini koruyarak gider kaydına dönüştürülür.
            yeni_tur = "gider"
            yeni_kaynak = "elle"
            if yeni_kat_id is None:
                yeni_kat_id = faiz_kategori_id
            if not (yeni_kat_ad or "").strip():
                yeni_kat_ad = "Kredi Faizi"
            donusturulen_faiz += 1
        elif tur == "kredi_odemesi":
            # Eski kredi ödemesi kayıtları bakiye ve rapor tutarlılığı için salt-okunur korunur.
            korunan_kredi_odemesi += 1

        imlec.execute(
            """
            INSERT INTO islemler_gecis (
                id,
                kullanici_id,
                hesap_id,
                hesap_adi_anlik,
                karsi_hesap_id,
                kategori_id,
                kategori_adi_anlik,
                tur,
                kaynak,
                tutar_kurus,
                tarih,
                aciklama,
                tekrarlayan_islem_id,
                tekrar_donemi,
                olusturma_zamani
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                islem_id,
                kul_id,
                hesap_id,
                hesap_adi_anlik,
                karsi_hesap_id,
                yeni_kat_id,
                yeni_kat_ad,
                yeni_tur,
                yeni_kaynak,
                tutar_kurus,
                tarih,
                aciklama,
                tekrar_id,
                tekrar_donemi,
                olusturma,
            ),
        )

    imlec.execute("DROP TABLE islemler")
    imlec.execute("ALTER TABLE islemler_gecis RENAME TO islemler")
    imlec.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS ux_islemler_tekrarlayan_donem
        ON islemler (tekrarlayan_islem_id, tekrar_donemi)
        WHERE tekrarlayan_islem_id IS NOT NULL
        """
    )
    return donusturulen_faiz, korunan_kredi_odemesi


def _tekrarlayan_gecir(
    imlec, *, hesap_adi_eksik: bool, otomatik_olustur_eksik: bool
) -> None:
    if hesap_adi_eksik:
        imlec.execute(
            """
            ALTER TABLE tekrarlayan_islemler
            ADD COLUMN hesap_adi_anlik VARCHAR(100)
            """
        )
        imlec.execute(
            """
            UPDATE tekrarlayan_islemler
            SET hesap_adi_anlik = (
                SELECT h.ad FROM hesaplar AS h WHERE h.id = tekrarlayan_islemler.hesap_id
            )
            WHERE hesap_adi_anlik IS NULL AND hesap_id IS NOT NULL
            """
        )
    if otomatik_olustur_eksik:
        # Mevcut manuel onaylı şablonlar varsayılan olarak 0 (onaylı mod) korunur.
        imlec.execute(
            """
            ALTER TABLE tekrarlayan_islemler
            ADD COLUMN otomatik_olustur BOOLEAN NOT NULL DEFAULT 0
            """
        )


def sqlite_semasini_guncelle(
    engine_nesnesi: Engine,
    *,
    arsivli_kayitlari_aktifle: bool = False,
) -> dict[str, int | bool | str | None]:
    """Eski şemayı veri kaybı olmadan sadeleştirilmiş şemaya taşır."""
    bos_sonuc: dict[str, int | bool | str | None] = {
        "gecis_uygulandi": False,
        "yedek_yolu": None,
        "donusturulen_faiz": 0,
        "korunan_kredi_odemesi": 0,
        "aktiflestirilen_hesap": 0,
        "aktiflestirilen_kategori": 0,
        "yeniden_adlandirilan_kategori": 0,
    }
    if not str(engine_nesnesi.url).startswith("sqlite"):
        return bos_sonuc

    ham_baglanti = engine_nesnesi.raw_connection()
    imlec = ham_baglanti.cursor()
    onceki_isolation = ham_baglanti.isolation_level
    try:
        if ham_baglanti.in_transaction:
            ham_baglanti.rollback()

        analiz = _gecis_gereksinimi_analiz_et(imlec)
        gecis_gerekli = any(
            (
                analiz["hesap_gecis"],
                analiz["kat_gecis"],
                analiz["islem_gecis"],
                analiz["tekrar_gecis"],
            )
        )
        if not gecis_gerekli:
            return bos_sonuc

        arsivli_hesap = int(analiz["arsivli_hesap"])
        arsivli_kategori = int(analiz["arsivli_kategori"])
        if (arsivli_hesap > 0 or arsivli_kategori > 0) and not arsivli_kayitlari_aktifle:
            raise RuntimeError(
                "Arşivli kayıtlar tespit edildi "
                f"(hesap={arsivli_hesap}, kategori={arsivli_kategori}). "
                "Sessiz otomatik aktifleştirme engellendi; geçişi onaylamak için "
                "arsivli_kayitlari_aktifle=True parametresiyle çalıştırın."
            )

        yedek_yolu = _sqlite_yedegi_al(engine_nesnesi)

        # PRAGMA foreign_keys = OFF mutlaka transaction başlamadan önce uygulanmalıdır.
        ham_baglanti.isolation_level = None
        imlec.execute("PRAGMA foreign_keys = OFF")
        imlec.execute("BEGIN IMMEDIATE")

        aktif_hesap = 0
        aktif_kategori = 0
        yeniden_adlandirilan = 0
        donusturulen_faiz = 0
        korunan_odeme = 0

        try:
            if analiz["hesap_gecis"]:
                aktif_hesap = _hesaplar_gecir(imlec)
            if analiz["kat_gecis"]:
                aktif_kategori, yeniden_adlandirilan = _kategoriler_gecir(imlec)
            if analiz["islem_gecis"]:
                donusturulen_faiz, korunan_odeme = _islemler_gecir(imlec)
            if analiz["tekrar_gecis"]:
                _tekrarlayan_gecir(
                    imlec,
                    hesap_adi_eksik=bool(analiz["tekrar_eksik_hesap"]),
                    otomatik_olustur_eksik=bool(analiz["tekrar_eksik_otomatik"]),
                )

            imlec.execute("PRAGMA foreign_key_check")
            bozuk_fk = imlec.fetchall()
            if bozuk_fk:
                raise RuntimeError(f"Şema geçişi sonrası FK tutarsızlığı: {bozuk_fk}")

            imlec.execute("COMMIT")
        except Exception:
            if ham_baglanti.in_transaction:
                imlec.execute("ROLLBACK")
            raise

        return {
            "gecis_uygulandi": True,
            "yedek_yolu": yedek_yolu,
            "donusturulen_faiz": donusturulen_faiz,
            "korunan_kredi_odemesi": korunan_odeme,
            "aktiflestirilen_hesap": aktif_hesap,
            "aktiflestirilen_kategori": aktif_kategori,
            "yeniden_adlandirilan_kategori": yeniden_adlandirilan,
        }
    finally:
        try:
            if ham_baglanti.in_transaction:
                imlec.execute("ROLLBACK")
            imlec.execute("PRAGMA foreign_keys = ON")
        finally:
            ham_baglanti.isolation_level = onceki_isolation
            imlec.close()
            ham_baglanti.close()
