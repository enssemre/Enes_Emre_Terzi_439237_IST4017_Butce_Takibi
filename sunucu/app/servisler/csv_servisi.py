"""E4 CSV dışa aktarma, sütun eşleştirmeli önizleme, tekrar kontrolü ve atomik içe aktarma."""

import csv
import io
import re
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.modeller import (
    AZAMI_TUTAR_KURUS,
    CsvIceAktarCikti,
    CsvIceAktarGirdi,
    CsvOnizlemeCikti,
    CsvOnizlemeSatirCikti,
    IslemTuru,
    KategoriTuru,
    tarih_bicimini_dogrula,
)
from app.orm_modeller import HesapDB, IslemDB, KategoriDB, KrediEkstresiDB
from app.servisler.arsiv_servisi import suresi_dolan_arsivleri_temizle
from app.servisler.hesap_servisi import HesapServisi
from app.servisler.islem_servisi import IslemServisi
from app.servisler.kategori_servisi import KategoriServisi
from app.servisler.rapor_servisi import hesap_etiketi_coz, kategori_etiketi_coz

AZAMI_CSV_BOYUT_BAYT = 2 * 1024 * 1024  # 2 MB
AZAMI_CSV_SATIR_SAYISI = 1000
FORMUL_ONEKLERI = ("=", "+", "-", "@", "\t", "\r")

_TR_CEVIRI = str.maketrans(
    {
        "ç": "c",
        "ğ": "g",
        "ı": "i",
        "İ": "i",
        "ö": "o",
        "ş": "s",
        "ü": "u",
        "Ç": "c",
        "Ğ": "g",
        "Ö": "o",
        "Ş": "s",
        "Ü": "u",
    }
)


def _simdi_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _turkce_kucuk(metin: str) -> str:
    return metin.strip().replace("I", "ı").replace("İ", "i").lower()


def _turkce_ascii_anahtar(metin: str) -> str:
    temiz = metin.strip().translate(_TR_CEVIRI).lower()
    return re.sub(r"\s+", " ", temiz)


def _aciklama_tekrar_anahtari(aciklama: str) -> str:
    """Açıklamayı tekrar kontrolü için Türkçe küçük harf ve tek boşluk biçimine indirger."""
    return _turkce_kucuk(re.sub(r"\s+", " ", aciklama.strip()))


def _tekrar_anahtari(
    tarih: str, tutar_kurus: int, tur: str, aciklama: str
) -> tuple[str, int, str, str]:
    """Önizleme, veritabanı ve paket içi tekrar kontrolü için ortak kanonik anahtar.

    `supheli_tekrar` satırları seçilemez ve sunucuda `409` ile reddedildiğinden,
    aynı hesap/tarih/tutar/türde farklı açıklamalı gerçek işlemlerin (ör. aynı
    gün 50 TL 'Kahve' ve 50 TL 'Taksi') yanlışlıkla engellenmesini önlemek için
    açıklama normalize edilerek anahtara dâhil edilir. Boş açıklamalı eşleşmeler
    ile yalnızca büyük/küçük harf veya fazla boşluk farkı bulunan kayıtlar
    hem önizlemede hem içe aktarmada tutarlı biçimde şüpheli tekrar sayılır.
    """
    return (tarih, tutar_kurus, tur, _aciklama_tekrar_anahtari(aciklama))


def _formul_kacir(deger: str) -> str:
    """CSV formül enjeksiyonunu (Excel/Sheets `=`, `+`, `-`, `@`) önler."""
    if deger and deger[0] in FORMUL_ONEKLERI:
        return "'" + deger
    return deger


def _kurus_tl_metni(kurus: int) -> str:
    tam = kurus // 100
    kesir = kurus % 100
    return f"{tam},{kesir:02d}"


def _csv_metnini_coz(icerik: bytes) -> str:
    if not icerik or not icerik.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Yüklenen CSV dosyası boş olamaz",
        )
    if len(icerik) > AZAMI_CSV_BOYUT_BAYT:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="CSV dosyası en fazla 2 MB olabilir",
        )

    for kodlama in ("utf-8-sig", "utf-8", "cp1254"):
        try:
            metin = icerik.decode(kodlama)
            if metin.strip():
                return metin
        except UnicodeDecodeError:
            continue

    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        detail="CSV dosyası UTF-8 veya Windows-1254 kodlamasında olmalıdır",
    )


def _ayirici_sec(metin: str, istenen: str | None) -> str:
    if istenen is not None and istenen != "":
        temiz = "\t" if istenen == "\\t" else istenen
        if temiz not in (",", ";", "\t"):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Desteklenen CSV ayırıcıları yalnızca ',', ';' veya TAB olabilir",
            )
        return temiz

    ilk_satir = next((s for s in metin.splitlines() if s.strip()), "")
    sayimlar = {
        ";": ilk_satir.count(";"),
        ",": ilk_satir.count(","),
        "\t": ilk_satir.count("\t"),
    }
    en_iyi = max([";", ",", "\t"], key=lambda k: sayimlar[k])
    return en_iyi if sayimlar[en_iyi] > 0 else ","


def _tarih_ayristir(metin: str) -> str:
    temiz = metin.strip()
    if not temiz:
        raise ValueError("Tarih alanı boş")

    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", temiz):
        return tarih_bicimini_dogrula(temiz)

    if re.fullmatch(r"\d{4}/\d{2}/\d{2}", temiz):
        return tarih_bicimini_dogrula(temiz.replace("/", "-"))

    eslesme = re.fullmatch(r"(\d{1,2})[./](\d{1,2})[./](\d{4})", temiz)
    if eslesme:
        gun, ay, yil = int(eslesme.group(1)), int(eslesme.group(2)), int(eslesme.group(3))
        if not (1900 <= yil <= 2100):
            raise ValueError("Tarih yılı 1900-2100 aralığında olmalıdır")
        return date(yil, ay, gun).isoformat()

    raise ValueError(f"Geçersiz tarih biçimi: {temiz}")


def _tutar_ayristir(metin: str) -> tuple[int, int]:
    """Tutar metninden `(isaret, mutlak_kurus)` üretir (`1.250,50`, `-85,00`, `1250.50`)."""
    temiz = (
        metin.strip()
        .replace("\xa0", "")
        .replace("TRY", "")
        .replace("try", "")
        .replace("TL", "")
        .replace("tl", "")
        .replace("₺", "")
        .replace(" ", "")
    )
    if not temiz:
        raise ValueError("Tutar alanı boş")

    isaret = 1
    if temiz.startswith("-"):
        isaret = -1
        temiz = temiz[1:]
    elif temiz.startswith("+"):
        temiz = temiz[1:]
    elif temiz.endswith("-"):
        isaret = -1
        temiz = temiz[:-1]

    if not temiz or not re.fullmatch(r"[0-9.,]+", temiz):
        raise ValueError(f"Geçersiz tutar değeri: {metin.strip()}")

    if "," in temiz and "." in temiz:
        if temiz.rfind(",") > temiz.rfind("."):
            # Türkçe biçim: 1.250,50
            temiz = temiz.replace(".", "").replace(",", ".")
        else:
            # İngilizce biçim: 1,250.50
            temiz = temiz.replace(",", "")
    elif "," in temiz:
        if temiz.count(",") > 1:
            raise ValueError(f"Geçersiz tutar biçimi: {metin.strip()}")
        sag = temiz.split(",")[1]
        if len(sag) > 2:
            raise ValueError(f"Tutar en fazla 2 ondalık basamak içerebilir: {metin.strip()}")
        temiz = temiz.replace(",", ".")
    elif "." in temiz:
        if temiz.count(".") > 1:
            # Ör. 1.250.000 binlik ayracı kontrolü
            parcalar = temiz.split(".")
            if all(len(p) == 3 for p in parcalar[1:]) and 1 <= len(parcalar[0]) <= 3:
                temiz = "".join(parcalar)
            else:
                raise ValueError(f"Geçersiz tutar biçimi: {metin.strip()}")
        else:
            sag = temiz.split(".")[1]
            if len(sag) > 2:
                raise ValueError(
                    f"Tutar en fazla 2 ondalık basamak içerebilir: {metin.strip()}"
                )

    try:
        deger = Decimal(temiz)
    except InvalidOperation:
        raise ValueError(f"Tutar sayıya çevrilemedi: {metin.strip()}") from None

    kurus_decimal = deger * Decimal(100)
    if kurus_decimal != kurus_decimal.to_integral_value():
        raise ValueError(f"Tutar kuruş basamağını aşıyor: {metin.strip()}")

    kurus = int(kurus_decimal)
    if kurus <= 0:
        raise ValueError("Tutar sıfırdan büyük olmalıdır")
    if kurus > AZAMI_TUTAR_KURUS:
        raise ValueError("Tutar izin verilen üst sınırı aşıyor")
    return isaret, kurus


def _tur_ayristir(metin: str) -> Literal["gelir", "gider", "iade"]:
    anahtar = _turkce_ascii_anahtar(metin)
    if anahtar in ("iade", "iptal", "refund", "chargeback"):
        return "iade"
    if anahtar in ("gelir", "alacak", "giris", "+", "credit", "cr"):
        return "gelir"
    if anahtar in ("gider", "borc", "harcama", "cikis", "-", "debit", "dr"):
        return "gider"
    raise ValueError(f"Tanınmayan işlem türü: {metin.strip()}")


class CsvServisi:
    """Kullanıcıya özel CSV dışa aktarma, önizleme ve tek transaction'da içe aktarma."""

    def __init__(self, db: Session, kullanici_id: int) -> None:
        self.db = db
        self.kullanici_id = kullanici_id

    def disa_aktar(
        self,
        *,
        baslangic: str | None = None,
        bitis: str | None = None,
        hesap_id: int | None = None,
        kategori_id: int | None = None,
        tur: IslemTuru | None = None,
    ) -> str:
        suresi_dolan_arsivleri_temizle(self.db, self.kullanici_id)

        kosullar = [IslemDB.kullanici_id == self.kullanici_id]
        if baslangic is not None:
            try:
                kosullar.append(IslemDB.tarih >= tarih_bicimini_dogrula(baslangic))
            except ValueError as err:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=str(err),
                ) from None

        if bitis is not None:
            try:
                kosullar.append(IslemDB.tarih <= tarih_bicimini_dogrula(bitis))
            except ValueError as err:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=str(err),
                ) from None

        if hesap_id is not None:
            kosullar.append(
                or_(
                    IslemDB.hesap_id == hesap_id,
                    IslemDB.karsi_hesap_id == hesap_id,
                )
            )
        if kategori_id is not None:
            kosullar.append(IslemDB.kategori_id == kategori_id)
        if tur is not None:
            kosullar.append(IslemDB.tur == tur)

        islemler = (
            self.db.execute(
                select(IslemDB)
                .options(joinedload(IslemDB.hesap), joinedload(IslemDB.kategori))
                .where(*kosullar)
                .order_by(IslemDB.tarih.desc(), IslemDB.id.desc())
            )
            .scalars()
            .all()
        )

        tampon = io.StringIO()
        tampon.write("\ufeff")
        yazici = csv.writer(tampon, lineterminator="\r\n")
        yazici.writerow(
            [
                "tarih",
                "tur",
                "kaynak",
                "hesap",
                "kategori",
                "tutar_tl",
                "tutar_kurus",
                "aciklama",
            ]
        )
        for islem in islemler:
            hesap_adi = hesap_etiketi_coz(
                islem.hesap_id, islem.hesap, islem.hesap_adi_anlik
            )
            kategori_adi, _, _ = kategori_etiketi_coz(
                islem.kategori_id,
                islem.kategori,
                islem.kategori_adi_anlik,
                islem_turu=islem.tur,
            )
            yazici.writerow(
                [
                    islem.tarih,
                    islem.tur,
                    islem.kaynak,
                    _formul_kacir(hesap_adi),
                    _formul_kacir(kategori_adi),
                    _kurus_tl_metni(islem.tutar_kurus),
                    str(islem.tutar_kurus),
                    _formul_kacir(islem.aciklama),
                ]
            )
        return tampon.getvalue()

    def _varsayilan_kategori_dogrula(
        self, kategori_id: int | None, beklenen_tur: KategoriTuru
    ) -> KategoriDB | None:
        if kategori_id is None:
            return None
        kategori = KategoriServisi(self.db, self.kullanici_id).aktif_kategori_dogrula(
            kategori_id
        )
        if kategori.tur != beklenen_tur:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Varsayılan {beklenen_tur} kategorisi uyumlu türde olmalıdır",
            )
        return kategori

    def _kullanici_kategorileri_haritasi(
        self,
    ) -> tuple[
        dict[tuple[str, str], KategoriDB],
        dict[tuple[str, str], KategoriDB],
        dict[tuple[str, str], KategoriDB],
    ]:
        kategoriler = (
            self.db.execute(
                select(KategoriDB)
                .where(
                    or_(
                        KategoriDB.kullanici_id.is_(None),
                        KategoriDB.kullanici_id == self.kullanici_id,
                    )
                )
                .order_by(KategoriDB.kullanici_id.is_(None))
            )
            .scalars()
            .all()
        )
        aktif_tam: dict[tuple[str, str], KategoriDB] = {}
        aktif_ascii: dict[tuple[str, str], KategoriDB] = {}
        arsiv_anahtarlari: dict[tuple[str, str], KategoriDB] = {}
        for kat in kategoriler:
            tam_k = (_turkce_kucuk(kat.ad), kat.tur)
            ascii_k = (_turkce_ascii_anahtar(kat.ad), kat.tur)
            if kat.arsivlendi_mi:
                arsiv_anahtarlari.setdefault(tam_k, kat)
                arsiv_anahtarlari.setdefault(ascii_k, kat)
            else:
                aktif_tam.setdefault(tam_k, kat)
                aktif_ascii.setdefault(ascii_k, kat)
        return aktif_tam, aktif_ascii, arsiv_anahtarlari

    def onizle(
        self,
        *,
        icerik: bytes,
        hesap_id: int,
        tarih_sutunu: str,
        tutar_sutunu: str,
        aciklama_sutunu: str,
        tur_sutunu: str | None = None,
        kategori_sutunu: str | None = None,
        ayirici: str | None = None,
        varsayilan_gider_kategori_id: int | None = None,
        varsayilan_gelir_kategori_id: int | None = None,
    ) -> CsvOnizlemeCikti:
        suresi_dolan_arsivleri_temizle(self.db, self.kullanici_id)
        hesap = HesapServisi(self.db, self.kullanici_id).aktif_hesap_dogrula(hesap_id)

        varsayilan_gider = self._varsayilan_kategori_dogrula(
            varsayilan_gider_kategori_id, "gider"
        )
        varsayilan_gelir = self._varsayilan_kategori_dogrula(
            varsayilan_gelir_kategori_id, "gelir"
        )

        metin = _csv_metnini_coz(icerik)
        secilen_ayirici = _ayirici_sec(metin, ayirici)
        okuyucu = csv.reader(io.StringIO(metin), delimiter=secilen_ayirici)

        try:
            ham_basliklar = next(okuyucu)
        except StopIteration:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="CSV dosyasında başlık satırı bulunamadı",
            ) from None

        basliklar = [b.strip() for b in ham_basliklar]
        if not any(basliklar):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="CSV başlık satırı boş",
            )

        sutun_indeksleri = {ad: i for i, ad in enumerate(basliklar) if ad}

        def _sutun_indeksi_bul(istenen_ad: str | None, zorunlu: bool, etiket: str) -> int | None:
            if not istenen_ad or not istenen_ad.strip():
                if zorunlu:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                        detail=f"{etiket} sütunu seçilmelidir",
                    )
                return None
            temiz = istenen_ad.strip()
            if temiz not in sutun_indeksleri:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"CSV içinde '{temiz}' sütunu bulunamadı",
                )
            return sutun_indeksleri[temiz]

        tarih_idx = _sutun_indeksi_bul(tarih_sutunu, True, "Tarih")
        tutar_idx = _sutun_indeksi_bul(tutar_sutunu, True, "Tutar")
        aciklama_idx = _sutun_indeksi_bul(aciklama_sutunu, True, "Açıklama")
        tur_idx = _sutun_indeksi_bul(tur_sutunu, False, "Tür")
        kategori_idx = _sutun_indeksi_bul(kategori_sutunu, False, "Kategori")
        assert tarih_idx is not None and tutar_idx is not None and aciklama_idx is not None

        veri_satirlari = [
            satir for satir in okuyucu if any(hucre.strip() for hucre in satir)
        ]
        if not veri_satirlari:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="CSV dosyasında aktarılacak veri satırı bulunamadı",
            )
        if len(veri_satirlari) > AZAMI_CSV_SATIR_SAYISI:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Tek seferde en fazla {AZAMI_CSV_SATIR_SAYISI} satır önizlenebilir",
            )

        aktif_tam, aktif_ascii, arsiv_anahtarlari = (
            self._kullanici_kategorileri_haritasi()
        )

        # Mevcut veritabanı kayıtları dosya içi kuralla aynı anahtarla tekrar kontrolüne alınır.
        mevcut_db_kayitlari = self.db.execute(
            select(
                IslemDB.tarih,
                IslemDB.tutar_kurus,
                IslemDB.tur,
                IslemDB.aciklama,
                IslemDB.id,
            ).where(
                IslemDB.kullanici_id == self.kullanici_id,
                IslemDB.hesap_id == hesap.id,
                IslemDB.tur.in_(("gelir", "gider")),
            )
        ).all()
        db_tekrar_haritasi: dict[tuple[str, int, str, str], int] = {
            _tekrar_anahtari(t_tarih, int(t_tutar), t_tur, t_aciklama): int(t_id)
            for t_tarih, t_tutar, t_tur, t_aciklama, t_id in mevcut_db_kayitlari
        }

        en_yuksek_ekstre_donemi: str | None = None
        if hesap.tur == "kredi":
            en_yuksek_ekstre_donemi = self.db.scalar(
                select(KrediEkstresiDB.donem)
                .where(
                    KrediEkstresiDB.kullanici_id == self.kullanici_id,
                    KrediEkstresiDB.kredi_hesap_id == hesap.id,
                )
                .order_by(KrediEkstresiDB.donem.desc())
                .limit(1)
            )

        bilgi_notu = (
            "Kredi kartı CSV dosyasında tür sütunu seçilmediği için pozitif tutarlar "
            "gider (harcama) olarak yorumlandı; negatif tutarlı veya iade satırları "
            "desteklenmediği için hatalı olarak işaretlendi."
            if hesap.tur == "kredi" and tur_idx is None
            else None
        )

        gorulen_dosya_satirlari: dict[tuple[str, int, str, str], int] = {}
        onizleme_satirlari: list[CsvOnizlemeSatirCikti] = []
        aktarilabilir_sayisi = 0
        supheli_tekrar_sayisi = 0
        hatali_sayisi = 0

        def _hucre(satir: list[str], idx: int | None) -> str:
            if idx is None or idx >= len(satir):
                return ""
            return satir[idx].strip()

        for sira, satir in enumerate(veri_satirlari, start=1):
            ham_tarih = _hucre(satir, tarih_idx)
            ham_tutar = _hucre(satir, tutar_idx)
            ham_aciklama = _hucre(satir, aciklama_idx)[:255]
            ham_tur = _hucre(satir, tur_idx)
            ham_kategori = _hucre(satir, kategori_idx)

            nedenler: list[str] = []
            cozulen_tarih: str | None = None
            tutar_isaret: int | None = None
            cozulen_kurus: int | None = None
            cozulen_tur: KategoriTuru | None = None
            cozulen_kategori: KategoriDB | None = None
            eslesen_islem_id: int | None = None

            try:
                cozulen_tarih = _tarih_ayristir(ham_tarih)
            except ValueError as err:
                nedenler.append(str(err))

            try:
                tutar_isaret, cozulen_kurus = _tutar_ayristir(ham_tutar)
            except ValueError as err:
                nedenler.append(str(err))

            # Karar 3: Kredi kartında tür sütunu yoksa pozitif tutarlar gider,
            # negatif/iade satırları desteklenmediği için hatalı işaretlenir.
            if tur_idx is not None:
                if not ham_tur:
                    nedenler.append("Tür sütunu bu satırda boş")
                else:
                    try:
                        ham_tur_kod = _tur_ayristir(ham_tur)
                        if ham_tur_kod == "iade":
                            nedenler.append(
                                "İade satırları CSV aktarımında desteklenmiyor"
                            )
                        elif hesap.tur == "kredi" and ham_tur_kod != "gider":
                            nedenler.append(
                                "Kredi kartı hesabına yalnızca gider işlemi aktarılabilir; gelir veya iade desteklenmiyor"
                            )
                        else:
                            cozulen_tur = ham_tur_kod
                    except ValueError as err:
                        nedenler.append(str(err))
            elif tutar_isaret is not None:
                if hesap.tur == "kredi":
                    if tutar_isaret < 0:
                        nedenler.append(
                            "Kredi kartı CSV aktarımında negatif tutarlı iade satırları desteklenmiyor"
                        )
                    else:
                        cozulen_tur = "gider"
                else:
                    cozulen_tur = "gider" if tutar_isaret < 0 else "gelir"

            if (
                hesap.tur == "kredi"
                and cozulen_tarih is not None
                and en_yuksek_ekstre_donemi is not None
                and cozulen_tarih[:7] <= en_yuksek_ekstre_donemi
            ):
                nedenler.append(
                    f"Kredi kartında {cozulen_tarih[:7]} veya daha yeni bir ekstre dönemi bulunduğu için harcama aktarılamaz"
                )

            if cozulen_tur is not None:
                if ham_kategori:
                    tam_anahtar = (_turkce_kucuk(ham_kategori), cozulen_tur)
                    ascii_anahtar = (_turkce_ascii_anahtar(ham_kategori), cozulen_tur)
                    cozulen_kategori = aktif_tam.get(tam_anahtar) or aktif_ascii.get(
                        ascii_anahtar
                    )
                    if cozulen_kategori is None:
                        arsiv_kat = arsiv_anahtarlari.get(
                            tam_anahtar
                        ) or arsiv_anahtarlari.get(ascii_anahtar)
                        if arsiv_kat is not None:
                            nedenler.append(
                                f"'{ham_kategori}' kategorisi arşivlenmiş; aktif bir kategori seçin"
                            )
                        else:
                            cozulen_kategori = (
                                varsayilan_gider
                                if cozulen_tur == "gider"
                                else varsayilan_gelir
                            )
                            if cozulen_kategori is None:
                                nedenler.append(
                                    f"'{ham_kategori}' için aktif {cozulen_tur} kategorisi eşleştirilemedi"
                                )
                else:
                    cozulen_kategori = (
                        varsayilan_gider
                        if cozulen_tur == "gider"
                        else varsayilan_gelir
                    )
                    if cozulen_kategori is None:
                        nedenler.append(
                            f"Satır için varsayılan aktif {cozulen_tur} kategorisi seçilmedi"
                        )

            if nedenler:
                durum = "hatali"
                hatali_sayisi += 1
            else:
                assert cozulen_tarih is not None
                assert cozulen_kurus is not None
                assert cozulen_tur is not None
                anahtar = _tekrar_anahtari(
                    cozulen_tarih, cozulen_kurus, cozulen_tur, ham_aciklama
                )
                if anahtar in db_tekrar_haritasi:
                    durum = "supheli_tekrar"
                    eslesen_islem_id = db_tekrar_haritasi[anahtar]
                    nedenler.append(
                        "Aynı hesap, tarih, tutar, tür ve açıklamada mevcut işlem kaydı bulundu"
                    )
                    supheli_tekrar_sayisi += 1
                elif anahtar in gorulen_dosya_satirlari:
                    onceki_no = gorulen_dosya_satirlari[anahtar]
                    durum = "supheli_tekrar"
                    nedenler.append(
                        f"Aynı CSV dosyasında {onceki_no}. satır ile yinelenen kayıt"
                    )
                    supheli_tekrar_sayisi += 1
                else:
                    gorulen_dosya_satirlari[anahtar] = sira
                    durum = "aktarilabilir"
                    aktarilabilir_sayisi += 1

            onizleme_satirlari.append(
                CsvOnizlemeSatirCikti(
                    satir_no=sira,
                    durum=durum,  # type: ignore[arg-type]
                    secilebilir_mi=(durum == "aktarilabilir"),
                    nedenler=nedenler,
                    tarih=cozulen_tarih,
                    tur=cozulen_tur,
                    tutar_kurus=cozulen_kurus,
                    aciklama=ham_aciklama,
                    kategori_id=cozulen_kategori.id if cozulen_kategori else None,
                    kategori_adi=cozulen_kategori.ad if cozulen_kategori else None,
                    eslesen_islem_id=eslesen_islem_id,
                    ham_tarih=ham_tarih,
                    ham_tutar=ham_tutar,
                    ham_tur=ham_tur,
                    ham_kategori=ham_kategori,
                )
            )

        return CsvOnizlemeCikti(
            hesap_id=hesap.id,
            hesap_adi=hesap.ad,
            hesap_turu=hesap.tur,  # type: ignore[arg-type]
            ayirici=secilen_ayirici,
            basliklar=basliklar,
            toplam_satir=len(onizleme_satirlari),
            aktarilabilir_sayisi=aktarilabilir_sayisi,
            supheli_tekrar_sayisi=supheli_tekrar_sayisi,
            hatali_sayisi=hatali_sayisi,
            bilgi_notu=bilgi_notu,
            satirlar=onizleme_satirlari,
        )

    def ice_aktar(self, veri: CsvIceAktarGirdi) -> CsvIceAktarCikti:
        """Seçilen geçerli satırları tek veritabanı transaction'ında atomik kaydeder.

        Karar 1 & 6 gereği şüpheli tekrar, arşivli/yetkisiz kaynak veya kredi
        ekstresi ihlalinde tüm transaction geri alınır; hiçbir satır eklenmez.
        """
        suresi_dolan_arsivleri_temizle(self.db, self.kullanici_id)
        hesap = HesapServisi(self.db, self.kullanici_id).aktif_hesap_dogrula(
            veri.hesap_id
        )

        mevcut_db_kayitlari = self.db.execute(
            select(
                IslemDB.tarih,
                IslemDB.tutar_kurus,
                IslemDB.tur,
                IslemDB.aciklama,
            ).where(
                IslemDB.kullanici_id == self.kullanici_id,
                IslemDB.hesap_id == hesap.id,
                IslemDB.tur.in_(("gelir", "gider")),
            )
        ).all()
        db_tekrar_kumesi: set[tuple[str, int, str, str]] = {
            _tekrar_anahtari(t_tarih, int(t_tutar), t_tur, t_aciklama)
            for t_tarih, t_tutar, t_tur, t_aciklama in mevcut_db_kayitlari
        }

        en_yuksek_ekstre_donemi: str | None = None
        if hesap.tur == "kredi":
            en_yuksek_ekstre_donemi = self.db.scalar(
                select(KrediEkstresiDB.donem)
                .where(
                    KrediEkstresiDB.kullanici_id == self.kullanici_id,
                    KrediEkstresiDB.kredi_hesap_id == hesap.id,
                )
                .order_by(KrediEkstresiDB.donem.desc())
                .limit(1)
            )

        islem_servisi = IslemServisi(self.db, self.kullanici_id)
        kategori_servisi = KategoriServisi(self.db, self.kullanici_id)
        anlik_bakiye = (
            islem_servisi._hesap_guncel_bakiye(hesap)
            if hesap.tur in ("nakit", "banka")
            else 0
        )

        gorulen_satir_nolari: set[int] = set()
        gorulen_paket_anahtarlari: set[tuple[str, int, str, str]] = set()
        eklenenler: list[IslemDB] = []
        simdi = _simdi_iso()

        try:
            for satir in veri.satirlar:
                if satir.satir_no in gorulen_satir_nolari:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                        detail=f"Satır {satir.satir_no} yinelenen satır numarası içeriyor",
                    )
                gorulen_satir_nolari.add(satir.satir_no)

                kategori = kategori_servisi.aktif_kategori_dogrula(satir.kategori_id)
                if kategori.tur != satir.tur:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                        detail=f"Satır {satir.satir_no}: kategori türü işlem türüyle eşleşmiyor",
                    )
                if hesap.tur == "kredi":
                    if satir.tur != "gider":
                        raise HTTPException(
                            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                            detail=f"Satır {satir.satir_no}: kredi kartı hesabına yalnızca gider aktarılabilir",
                        )
                    if (
                        en_yuksek_ekstre_donemi is not None
                        and satir.tarih[:7] <= en_yuksek_ekstre_donemi
                    ):
                        raise HTTPException(
                            status_code=status.HTTP_409_CONFLICT,
                            detail=(
                                f"Satır {satir.satir_no}: ekstresi oluşturulmuş döneme "
                                "kredi kartı harcaması aktarılamaz; tüm aktarım geri alındı"
                            ),
                        )

                anahtar = _tekrar_anahtari(
                    satir.tarih, satir.tutar_kurus, satir.tur, satir.aciklama
                )
                if anahtar in db_tekrar_kumesi or anahtar in gorulen_paket_anahtarlari:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=(
                            f"Satır {satir.satir_no} şüpheli tekrar olduğu için "
                            "reddedildi; tüm aktarım geri alındı"
                        ),
                    )
                gorulen_paket_anahtarlari.add(anahtar)

                eksi_uyari = False
                if hesap.tur in ("nakit", "banka"):
                    if satir.tur == "gider":
                        anlik_bakiye -= satir.tutar_kurus
                        if anlik_bakiye < 0:
                            eksi_uyari = True
                    else:
                        anlik_bakiye += satir.tutar_kurus

                yeni_islem = IslemDB(
                    kullanici_id=self.kullanici_id,
                    hesap_id=hesap.id,
                    hesap_adi_anlik=hesap.ad,
                    kategori_id=kategori.id,
                    kategori_adi_anlik=kategori.ad,
                    tur=satir.tur,
                    kaynak="csv",
                    tutar_kurus=satir.tutar_kurus,
                    tarih=satir.tarih,
                    aciklama=satir.aciklama,
                    eksi_bakiye_uyari=eksi_uyari,
                    olusturma_zamani=simdi,
                )
                self.db.add(yeni_islem)
                eklenenler.append(yeni_islem)

            self.db.flush()
            self.db.commit()
        except HTTPException:
            self.db.rollback()
            raise
        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Veritabanı kısıt hatası nedeniyle CSV aktarımı geri alındı",
            ) from None
        except Exception:
            self.db.rollback()
            raise

        ciktilar = [
            islem_servisi._ciktisina_cevir(islem_servisi._islem_getir(kayit.id))
            for kayit in eklenenler
        ]
        return CsvIceAktarCikti(
            eklenen_adet=len(ciktilar),
            islemler=ciktilar,
            mesaj=f"{len(ciktilar)} işlem CSV üzerinden aktarıldı",
        )
