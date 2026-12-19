"""Mevcut SQLite veritabanı şemasını veri kaybı olmadan güncelleyen geçiş aracı.

SQLAlchemy `Base.metadata.create_all()` var olan tablolara sütun eklemez ve
yabancı anahtarların `ON DELETE` davranışını değiştirmez. Bu modül:
1. Eski şemadaki `islemler` tablosuna `kategori_adi_anlik`, `hesap_adi_anlik`,
   `kredi_ekstre_id`, nullable FK (`ON DELETE SET NULL`) ve benzersiz indeksleri,
2. Eski şemadaki `tekrarlayan_islemler` tablosuna `hesap_adi_anlik` sütununu
idempotent biçimde uygular.
"""

from sqlalchemy.engine import Engine


def _islemler_semasini_guncelle(ham_baglanti, imlec) -> tuple[bool, int]:
    """`islemler` tablosu eski şemadaysa mevcut veriyi koruyarak günceller."""
    imlec.execute("PRAGMA table_info(islemler)")
    tablo_bilgisi = imlec.fetchall()
    sutunlar = {satir[1] for satir in tablo_bilgisi}
    if not sutunlar:
        return False, 0

    hesap_id_nullable = any(
        satir[1] == "hesap_id" and int(satir[3]) == 0
        for satir in tablo_bilgisi
    )

    imlec.execute("PRAGMA foreign_key_list(islemler)")
    fk_satirlari = imlec.fetchall()
    kategori_fk_set_null = any(
        satir[2] == "kategoriler"
        and satir[3] == "kategori_id"
        and str(satir[6]).upper() == "SET NULL"
        for satir in fk_satirlari
    )
    hesap_fk_set_null = any(
        satir[2] == "hesaplar"
        and satir[3] == "hesap_id"
        and str(satir[6]).upper() == "SET NULL"
        for satir in fk_satirlari
    )

    imlec.execute("PRAGMA index_list(islemler)")
    indeksler = {satir[1] for satir in imlec.fetchall()}
    faiz_indeksi_var = "ux_islemler_kredi_faiz_ekstre" in indeksler
    kredi_ekstre_sutunu_var = "kredi_ekstre_id" in sutunlar
    hesap_adi_anlik_var = "hesap_adi_anlik" in sutunlar

    if (
        "kategori_adi_anlik" in sutunlar
        and kategori_fk_set_null
        and hesap_adi_anlik_var
        and hesap_id_nullable
        and hesap_fk_set_null
        and kredi_ekstre_sutunu_var
        and faiz_indeksi_var
    ):
        return False, 0

    # Yalnızca ekstre sütunu/indeksi eksikse artımlı geçiş uygulanır.
    if (
        "kategori_adi_anlik" in sutunlar
        and kategori_fk_set_null
        and hesap_adi_anlik_var
        and hesap_id_nullable
        and hesap_fk_set_null
    ):
        ham_baglanti.isolation_level = None
        imlec.execute("BEGIN IMMEDIATE")
        try:
            if not kredi_ekstre_sutunu_var:
                imlec.execute(
                    """
                    ALTER TABLE islemler
                    ADD COLUMN kredi_ekstre_id INTEGER
                    REFERENCES kredi_ekstreleri (id) ON DELETE SET NULL
                    """
                )
            if not faiz_indeksi_var:
                imlec.execute(
                    """
                    CREATE UNIQUE INDEX IF NOT EXISTS ux_islemler_kredi_faiz_ekstre
                    ON islemler (kredi_ekstre_id)
                    WHERE tur = 'kredi_faizi' AND kredi_ekstre_id IS NOT NULL
                    """
                )
            imlec.execute("PRAGMA foreign_key_check")
            bozuk_fk = imlec.fetchall()
            if bozuk_fk:
                raise RuntimeError(
                    f"Aşama 5 şema geçişi sonrası FK tutarsızlığı: {bozuk_fk}"
                )
            imlec.execute("COMMIT")
        except Exception:
            if ham_baglanti.in_transaction:
                imlec.execute("ROLLBACK")
            raise
        return True, 0

    # PRAGMA foreign_keys = OFF mutlaka transaction başlamadan önce uygulanmalıdır.
    ham_baglanti.isolation_level = None
    imlec.execute("PRAGMA foreign_keys = OFF")
    imlec.execute("BEGIN IMMEDIATE")
    try:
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
                asgari_alti_uyari BOOLEAN NOT NULL,
                eksi_bakiye_uyari BOOLEAN NOT NULL,
                tekrarlayan_islem_id INTEGER,
                tekrar_donemi VARCHAR(10),
                kredi_ekstre_id INTEGER,
                olusturma_zamani VARCHAR(40) NOT NULL,
                CONSTRAINT ck_islemler_tutar_pozitif CHECK (tutar_kurus > 0),
                FOREIGN KEY(kullanici_id) REFERENCES kullanicilar (id) ON DELETE CASCADE,
                FOREIGN KEY(hesap_id) REFERENCES hesaplar (id) ON DELETE SET NULL,
                FOREIGN KEY(karsi_hesap_id) REFERENCES hesaplar (id) ON DELETE SET NULL,
                FOREIGN KEY(kategori_id) REFERENCES kategoriler (id) ON DELETE SET NULL,
                FOREIGN KEY(tekrarlayan_islem_id) REFERENCES tekrarlayan_islemler (id) ON DELETE SET NULL,
                FOREIGN KEY(kredi_ekstre_id) REFERENCES kredi_ekstreleri (id) ON DELETE SET NULL
            )
            """
        )

        anlik_ifade = (
            "COALESCE(i.kategori_adi_anlik, k.ad)"
            if "kategori_adi_anlik" in sutunlar
            else "k.ad"
        )
        hesap_anlik_ifade = (
            "COALESCE(i.hesap_adi_anlik, h.ad)"
            if hesap_adi_anlik_var
            else "h.ad"
        )
        ekstre_ifade = "i.kredi_ekstre_id" if kredi_ekstre_sutunu_var else "NULL"
        imlec.execute(
            f"""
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
                asgari_alti_uyari,
                eksi_bakiye_uyari,
                tekrarlayan_islem_id,
                tekrar_donemi,
                kredi_ekstre_id,
                olusturma_zamani
            )
            SELECT
                i.id,
                i.kullanici_id,
                i.hesap_id,
                {hesap_anlik_ifade},
                i.karsi_hesap_id,
                i.kategori_id,
                {anlik_ifade},
                i.tur,
                i.kaynak,
                i.tutar_kurus,
                i.tarih,
                i.aciklama,
                i.asgari_alti_uyari,
                i.eksi_bakiye_uyari,
                i.tekrarlayan_islem_id,
                i.tekrar_donemi,
                {ekstre_ifade},
                i.olusturma_zamani
            FROM islemler AS i
            LEFT JOIN kategoriler AS k ON k.id = i.kategori_id
            LEFT JOIN hesaplar AS h ON h.id = i.hesap_id
            """
        )
        tasinan_satir = imlec.rowcount if imlec.rowcount is not None else 0

        imlec.execute("DROP TABLE islemler")
        imlec.execute("ALTER TABLE islemler_gecis RENAME TO islemler")
        imlec.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS ux_islemler_tekrarlayan_donem
            ON islemler (tekrarlayan_islem_id, tekrar_donemi)
            WHERE tekrarlayan_islem_id IS NOT NULL
            """
        )
        imlec.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS ux_islemler_kredi_faiz_ekstre
            ON islemler (kredi_ekstre_id)
            WHERE tur = 'kredi_faizi' AND kredi_ekstre_id IS NOT NULL
            """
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
    finally:
        if ham_baglanti.in_transaction:
            imlec.execute("ROLLBACK")
        imlec.execute("PRAGMA foreign_keys = ON")

    return True, tasinan_satir


def _tekrarlayan_islemler_semasini_guncelle(ham_baglanti, imlec) -> bool:
    """`tekrarlayan_islemler` tablosunda `hesap_adi_anlik` eksikse ekler ve doldurur."""
    imlec.execute("PRAGMA table_info(tekrarlayan_islemler)")
    sutunlar = {satir[1] for satir in imlec.fetchall()}
    if not sutunlar or "hesap_adi_anlik" in sutunlar:
        return False

    ham_baglanti.isolation_level = None
    imlec.execute("BEGIN IMMEDIATE")
    try:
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
        imlec.execute("PRAGMA foreign_key_check")
        bozuk_fk = imlec.fetchall()
        if bozuk_fk:
            raise RuntimeError(
                f"Tekrarlayan işlemler şema geçişi sonrası FK tutarsızlığı: {bozuk_fk}"
            )
        imlec.execute("COMMIT")
    except Exception:
        if ham_baglanti.in_transaction:
            imlec.execute("ROLLBACK")
        raise
    return True


def sqlite_semasini_guncelle(engine_nesnesi: Engine) -> dict[str, int | bool]:
    """`islemler` ve `tekrarlayan_islemler` tablolarını mevcut veriyi koruyarak günceller."""
    if not str(engine_nesnesi.url).startswith("sqlite"):
        return {"gecis_uygulandi": False, "guncellenen_islem": 0}

    ham_baglanti = engine_nesnesi.raw_connection()
    imlec = ham_baglanti.cursor()
    onceki_isolation = ham_baglanti.isolation_level
    try:
        # Mevcut oturum açık transaction içindeyse önce kapatılıp PRAGMA temiz uygulanır.
        if ham_baglanti.in_transaction:
            ham_baglanti.rollback()

        islemler_guncellendi, tasinan_satir = _islemler_semasini_guncelle(
            ham_baglanti, imlec
        )
        tekrarlayan_guncellendi = _tekrarlayan_islemler_semasini_guncelle(
            ham_baglanti, imlec
        )
        return {
            "gecis_uygulandi": islemler_guncellendi or tekrarlayan_guncellendi,
            "guncellenen_islem": tasinan_satir,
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
