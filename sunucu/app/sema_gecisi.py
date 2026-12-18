"""Mevcut SQLite veritabanı şemasını veri kaybı olmadan güncelleyen geçiş aracı.

SQLAlchemy `Base.metadata.create_all()` var olan tablolara sütun eklemez ve
yabancı anahtarların `ON DELETE` davranışını değiştirmez. Bu modül, eski
Aşama 1-3 şemasıyla oluşturulmuş `islemler` tablosuna `kategori_adi_anlik`
sütununu ve `kategori_id -> kategoriler(id) ON DELETE SET NULL` kuralını
idempotent biçimde uygular.
"""

from sqlalchemy.engine import Engine


def sqlite_semasini_guncelle(engine_nesnesi: Engine) -> dict[str, int | bool]:
    """`islemler` tablosu eski şemadaysa mevcut veriyi koruyarak yeniden kurar."""
    if not str(engine_nesnesi.url).startswith("sqlite"):
        return {"gecis_uygulandi": False, "guncellenen_islem": 0}

    ham_baglanti = engine_nesnesi.raw_connection()
    imlec = ham_baglanti.cursor()
    onceki_isolation = ham_baglanti.isolation_level
    try:
        # Mevcut oturum açık transaction içindeyse önce kapatılıp PRAGMA temiz uygulanır.
        if ham_baglanti.in_transaction:
            ham_baglanti.rollback()

        imlec.execute("PRAGMA table_info(islemler)")
        sutunlar = {satir[1] for satir in imlec.fetchall()}
        if not sutunlar:
            return {"gecis_uygulandi": False, "guncellenen_islem": 0}

        imlec.execute("PRAGMA foreign_key_list(islemler)")
        fk_satirlari = imlec.fetchall()
        kategori_fk_set_null = any(
            satir[2] == "kategoriler"
            and satir[3] == "kategori_id"
            and str(satir[6]).upper() == "SET NULL"
            for satir in fk_satirlari
        )

        if "kategori_adi_anlik" in sutunlar and kategori_fk_set_null:
            return {"gecis_uygulandi": False, "guncellenen_islem": 0}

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
                    hesap_id INTEGER NOT NULL,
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
                    olusturma_zamani VARCHAR(40) NOT NULL,
                    CONSTRAINT ck_islemler_tutar_pozitif CHECK (tutar_kurus > 0),
                    FOREIGN KEY(kullanici_id) REFERENCES kullanicilar (id) ON DELETE CASCADE,
                    FOREIGN KEY(hesap_id) REFERENCES hesaplar (id) ON DELETE CASCADE,
                    FOREIGN KEY(karsi_hesap_id) REFERENCES hesaplar (id) ON DELETE SET NULL,
                    FOREIGN KEY(kategori_id) REFERENCES kategoriler (id) ON DELETE SET NULL,
                    FOREIGN KEY(tekrarlayan_islem_id) REFERENCES tekrarlayan_islemler (id) ON DELETE SET NULL
                )
                """
            )

            anlik_ifade = (
                "COALESCE(i.kategori_adi_anlik, k.ad)"
                if "kategori_adi_anlik" in sutunlar
                else "k.ad"
            )
            imlec.execute(
                f"""
                INSERT INTO islemler_gecis (
                    id,
                    kullanici_id,
                    hesap_id,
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
                    olusturma_zamani
                )
                SELECT
                    i.id,
                    i.kullanici_id,
                    i.hesap_id,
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
                    i.olusturma_zamani
                FROM islemler AS i
                LEFT JOIN kategoriler AS k ON k.id = i.kategori_id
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
        try:
            if ham_baglanti.in_transaction:
                imlec.execute("ROLLBACK")
            imlec.execute("PRAGMA foreign_keys = ON")
        finally:
            ham_baglanti.isolation_level = onceki_isolation
            imlec.close()
            ham_baglanti.close()

    return {"gecis_uygulandi": True, "guncellenen_islem": tasinan_satir}
