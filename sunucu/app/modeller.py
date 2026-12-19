"""Pydantic 2 istek ve yanıt şemaları.

Python tarafında `snake_case` yazılan alanlar `KamelModel` taban sınıfı sayesinde
JSON sözleşmesinde otomatik olarak `camelCase` biçimine dönüştürülür. OAuth2
standardı gereği yalnızca `Token` modeli `snake_case` alan adlarını korur.
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.alias_generators import to_camel

AZAMI_TUTAR_KURUS = 1_000_000_000_000  # 10 milyar TL üst sınırı (taşma koruması)
AZAMI_FAIZ_ORANI_BP = 10_000  # %100,00 aylık faiz oranı üst sınırı (baz puan)

RolTuru = Literal["kullanici", "yonetici"]
HesapTuru = Literal["nakit", "banka", "kredi"]
KategoriTuru = Literal["gelir", "gider"]
IslemTuru = Literal["gelir", "gider", "kredi_odemesi", "kredi_faizi"]
IslemKaynagi = Literal["elle", "csv", "tekrarlayan", "kredi_odeme", "kredi_faiz"]
OdemeTipi = Literal["asgari", "tam", "ozel"]
CsvSatirDurumu = Literal["aktarilabilir", "supheli_tekrar", "hatali"]
TekrarSiklik = Literal["aylik"]


def ay_bicimini_dogrula(ay: str) -> str:
    """`YYYY-AA` ay biçimini doğrular; geçersizse ValueError fırlatır."""
    temiz = ay.strip()
    if len(temiz) != 7 or temiz[4] != "-":
        raise ValueError("Ay biçimi YYYY-AA olmalıdır")
    yil_metin, ay_metin = temiz[:4], temiz[5:]
    if not (yil_metin.isdigit() and ay_metin.isdigit()):
        raise ValueError("Ay biçimi YYYY-AA olmalıdır")
    yil_sayi = int(yil_metin)
    ay_sayi = int(ay_metin)
    if not (1900 <= yil_sayi <= 2100 and 1 <= ay_sayi <= 12):
        raise ValueError("Ay değeri 01-12 arasında olmalıdır")
    return temiz


def tarih_bicimini_dogrula(tarih: str) -> str:
    """`YYYY-MM-DD` ISO takvim tarihini doğrular."""
    temiz = tarih.strip()
    if len(temiz) != 10:
        raise ValueError("Tarih biçimi YYYY-MM-DD olmalıdır")
    date.fromisoformat(temiz)
    return temiz


def _bosluk_temizle_ve_dogrula(deger: str, alan_adi: str) -> str:
    temiz = deger.strip()
    if not temiz:
        raise ValueError(f"{alan_adi} boş olamaz")
    return temiz


def _sifre_bayt_siniri_dogrula(sifre: str) -> str:
    # bcrypt en fazla 72 UTF-8 bayt kabul eder; sessiz kırpmayı veya 500 hatasını
    # önlemek için sınır girdi aşamasında zorlanır.
    if len(sifre.encode("utf-8")) > 72:
        raise ValueError("Şifre en fazla 72 bayt olabilir")
    return sifre


class KamelModel(BaseModel):
    """Tüm API şemaları için snake_case <-> camelCase dönüşüm tabanı."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class Token(BaseModel):
    """OAuth2 `/auth/token` yanıtı (RFC 6749 gereği camelCase kullanmaz)."""

    access_token: str
    token_type: str = "bearer"


class SaglikCikti(KamelModel):
    """Kök sağlık uç noktası yanıt şeması."""

    durum: str
    uygulama: str
    surum: str
    mesaj: str


class MesajCikti(KamelModel):
    """Genel amaçlı kısa bilgilendirme yanıtı."""

    mesaj: str


class IlkHesapGirdi(KamelModel):
    """Kayıt veya ilk kurulum aşamasında oluşturulan ilk finans hesabı girdisi."""

    ad: str = Field(min_length=1, max_length=100)
    tur: HesapTuru
    acilis_kurus: int = Field(default=0, ge=0)
    kredi_limiti_kurus: int | None = Field(default=None, gt=0)

    @field_validator("ad")
    @classmethod
    def ad_bosluk_kontrol(cls, deger: str) -> str:
        return _bosluk_temizle_ve_dogrula(deger, "Hesap adı")

    @model_validator(mode="after")
    def kredi_limiti_tutarliligi(self) -> "IlkHesapGirdi":
        if self.tur != "kredi":
            self.kredi_limiti_kurus = None
        return self


class IlkHesapCikti(KamelModel):
    """İlk hesap oluşturma yanıtı."""

    id: int
    ad: str
    tur: HesapTuru
    acilis_kurus: int
    kredi_limiti_kurus: int | None
    olusturma_zamani: str


class KullaniciKayitGirdi(KamelModel):
    """`POST /auth/kayit` girdi şeması (proje kararı gereği e-posta alınmaz)."""

    ad: str = Field(min_length=1, max_length=80)
    soyad: str = Field(min_length=1, max_length=80)
    kullanici_adi: str = Field(
        min_length=3,
        max_length=50,
        pattern=r"^[a-zA-Z0-9_.-]+$",
    )
    sifre: str = Field(min_length=8, max_length=72)
    ilk_hesap: IlkHesapGirdi | None = None

    @field_validator("ad")
    @classmethod
    def ad_kontrol(cls, deger: str) -> str:
        return _bosluk_temizle_ve_dogrula(deger, "Ad")

    @field_validator("soyad")
    @classmethod
    def soyad_kontrol(cls, deger: str) -> str:
        return _bosluk_temizle_ve_dogrula(deger, "Soyad")

    @field_validator("sifre")
    @classmethod
    def sifre_bayt_kontrol(cls, deger: str) -> str:
        return _sifre_bayt_siniri_dogrula(deger)


class ProfilCikti(KamelModel):
    """Kullanıcı profil yanıtı (`sifre_ozeti` asla dışarı verilmez)."""

    id: int
    kullanici_adi: str
    ad: str
    soyad: str
    rol: RolTuru
    olusturma_zamani: str
    guncelleme_zamani: str
    aktif_hesap_sayisi: int
    ilk_kurulum_tamam: bool


class ProfilGuncelleGirdi(KamelModel):
    """`PATCH /profil` girdi şeması."""

    ad: str = Field(min_length=1, max_length=80)
    soyad: str = Field(min_length=1, max_length=80)
    kullanici_adi: str = Field(
        min_length=3,
        max_length=50,
        pattern=r"^[a-zA-Z0-9_.-]+$",
    )

    @field_validator("ad")
    @classmethod
    def ad_kontrol(cls, deger: str) -> str:
        return _bosluk_temizle_ve_dogrula(deger, "Ad")

    @field_validator("soyad")
    @classmethod
    def soyad_kontrol(cls, deger: str) -> str:
        return _bosluk_temizle_ve_dogrula(deger, "Soyad")


class SifreDegistirGirdi(KamelModel):
    """`PATCH /profil/sifre` girdi şeması."""

    mevcut_sifre: str = Field(min_length=1, max_length=72)
    yeni_sifre: str = Field(min_length=8, max_length=72)

    @field_validator("yeni_sifre")
    @classmethod
    def yeni_sifre_bayt_kontrol(cls, deger: str) -> str:
        return _sifre_bayt_siniri_dogrula(deger)


class VarsayilanKategoriGirdi(KamelModel):
    """Yönetici tarafından yönetilen varsayılan kategori girdi şeması."""

    ad: str = Field(min_length=1, max_length=80)
    tur: KategoriTuru

    @field_validator("ad")
    @classmethod
    def ad_kontrol(cls, deger: str) -> str:
        return _bosluk_temizle_ve_dogrula(deger, "Kategori adı")


class VarsayilanKategoriCikti(KamelModel):
    """Varsayılan kategori yanıt şeması."""

    id: int
    ad: str
    tur: KategoriTuru
    arsivlendi_mi: bool = False
    arsivlenme_zamani: str | None = None
    olusturma_zamani: str


class YonetimOzetiCikti(KamelModel):
    """Yöneticinin gördüğü kişisel veri içermeyen anonim sistem özeti."""

    toplam_kullanici_sayisi: int
    standart_kullanici_sayisi: int
    yonetici_sayisi: int
    varsayilan_kategori_sayisi: int
    toplam_hesap_sayisi: int
    toplam_islem_sayisi: int


class HesapOlusturGirdi(KamelModel):
    """Yeni finans hesabı oluşturma girdi şeması."""

    ad: str = Field(min_length=1, max_length=100)
    tur: HesapTuru
    acilis_kurus: int = Field(default=0, ge=0)
    kredi_limiti_kurus: int | None = Field(default=None, gt=0)

    @field_validator("ad")
    @classmethod
    def ad_kontrol(cls, deger: str) -> str:
        return _bosluk_temizle_ve_dogrula(deger, "Hesap adı")

    @model_validator(mode="after")
    def kredi_limiti_tutarliligi(self) -> "HesapOlusturGirdi":
        if self.tur != "kredi":
            self.kredi_limiti_kurus = None
        return self


class HesapGuncelleGirdi(KamelModel):
    """Finans hesabı güncelleme girdi şeması."""

    ad: str = Field(min_length=1, max_length=100)
    acilis_kurus: int = Field(ge=0)
    kredi_limiti_kurus: int | None = Field(default=None, gt=0)

    @field_validator("ad")
    @classmethod
    def ad_kontrol(cls, deger: str) -> str:
        return _bosluk_temizle_ve_dogrula(deger, "Hesap adı")


class HesapCikti(KamelModel):
    """Sunucuda güncel bakiyesi hesaplanmış finans hesabı yanıt şeması."""

    id: int
    ad: str
    tur: HesapTuru
    acilis_kurus: int
    guncel_bakiye_kurus: int
    borc_kurus: int
    eksi_bakiye_mi: bool
    kredi_limiti_kurus: int | None
    kredi_kullanim_yuzdesi: int | None
    arsivlendi_mi: bool
    arsivlenme_zamani: str | None
    kalici_silme_zamani: str | None
    olusturma_zamani: str


class HesapOzetiCikti(KamelModel):
    """Nakit/banka varlıkları, eksi bakiye borcu, kredi borcu ve net bakiye özeti."""

    nakit_banka_toplam_kurus: int
    eksi_bakiye_borc_kurus: int
    kredi_borcu_kurus: int
    net_bakiye_kurus: int
    aktif_hesap_sayisi: int
    arsivli_hesap_sayisi: int


class TopluArsivleGirdi(KamelModel):
    """Tüm hesapları veya seçili hesap türünü topluca 30 gün arşivleme girdisi."""

    tur: HesapTuru | None = None


class TopluArsivleCikti(KamelModel):
    """Toplu arşivleme işlem özeti."""

    arsivlenen_adet: int
    kalici_silme_zamani: str | None
    mesaj: str


class HesapIslemGecmisiCikti(KamelModel):
    """Bir hesabın geçmiş işlem hareketi (arşivdeki hesaplar için salt-okunur görünüm)."""

    id: int
    hesap_id: int | None
    hesap_adi: str | None = None
    karsi_hesap_id: int | None
    kategori_id: int | None
    kategori_adi: str | None = None
    kategori_silindi_mi: bool = False
    tur: IslemTuru
    kaynak: IslemKaynagi
    tutar_kurus: int
    tarih: str
    aciklama: str
    olusturma_zamani: str


class KategoriOlusturGirdi(KamelModel):
    """Kullanıcıya özel kategori oluşturma girdi şeması."""

    ad: str = Field(min_length=1, max_length=80)
    tur: KategoriTuru

    @field_validator("ad")
    @classmethod
    def ad_kontrol(cls, deger: str) -> str:
        return _bosluk_temizle_ve_dogrula(deger, "Kategori adı")


class KategoriGuncelleGirdi(KategoriOlusturGirdi):
    """Kullanıcıya özel kategori güncelleme girdi şeması."""


class KategoriCikti(KamelModel):
    """Kullanıcı ve varsayılan kategori yanıt şeması."""

    id: int
    ad: str
    tur: KategoriTuru
    varsayilan_mi: bool
    arsivlendi_mi: bool
    arsivlenme_zamani: str | None
    kalici_silme_zamani: str | None
    olusturma_zamani: str


class KategoriBagliButceOzeti(KamelModel):
    """Arşivli veya aktif kategoriye bağlı bütçe özeti (salt-okunur)."""

    id: int
    ay: str
    sinir_kurus: int


class KategoriBagliTekrarlayanOzeti(KamelModel):
    """Arşivli veya aktif kategoriye bağlı tekrarlayan işlem şablonu özeti."""

    id: int
    hesap_id: int | None
    tutar_kurus: int
    aciklama: str
    sonraki_tarih: str
    aktif_mi: bool


class KategoriBagliKayitOzetiCikti(KamelModel):
    """Kategoriye bağlı geçmiş işlem, bütçe ve tekrarlayan şablon özetleri."""

    kategori: KategoriCikti
    islem_sayisi: int
    butceler: list[KategoriBagliButceOzeti]
    tekrarlayanlar: list[KategoriBagliTekrarlayanOzeti]


class ButceOlusturGirdi(KamelModel):
    """Gider kategorisi için aylık bütçe oluşturma girdi şeması."""

    kategori_id: int = Field(gt=0)
    ay: str = Field(min_length=7, max_length=7)
    sinir_kurus: int = Field(gt=0, le=AZAMI_TUTAR_KURUS)

    @field_validator("ay")
    @classmethod
    def ay_kontrol(cls, deger: str) -> str:
        return ay_bicimini_dogrula(deger)


class ButceGuncelleGirdi(KamelModel):
    """Mevcut aylık bütçe sınırını güncelleme girdi şeması."""

    sinir_kurus: int = Field(gt=0, le=AZAMI_TUTAR_KURUS)


class ButceCikti(KamelModel):
    """Harcanan tutar ve doluluk yüzdesiyle aylık bütçe yanıt şeması."""

    id: int
    kategori_id: int
    kategori_adi: str
    kategori_arsivli_mi: bool
    ay: str
    sinir_kurus: int
    harcanan_kurus: int
    kalan_kurus: int
    yuzde: int
    olusturma_zamani: str


class IslemOlusturGirdi(KamelModel):
    """Yeni gelir/gider işlemi girdi şeması (tür seçilen kategoriden belirlenir)."""

    hesap_id: int = Field(gt=0)
    kategori_id: int = Field(gt=0)
    tutar_kurus: int = Field(gt=0, le=AZAMI_TUTAR_KURUS)
    tarih: str = Field(min_length=10, max_length=10)
    aciklama: str = Field(default="", max_length=255)

    @field_validator("tarih")
    @classmethod
    def tarih_kontrol(cls, deger: str) -> str:
        return tarih_bicimini_dogrula(deger)

    @field_validator("aciklama")
    @classmethod
    def aciklama_temizle(cls, deger: str) -> str:
        return deger.strip()


class IslemGuncelleGirdi(IslemOlusturGirdi):
    """Mevcut işlemi güncelleme girdi şeması."""


class IslemCikti(KamelModel):
    """İşlem yanıt şeması; silinmiş kategorilerde `Silinmiş kategori: [ad]` döner."""

    id: int
    hesap_id: int | None
    hesap_adi: str
    karsi_hesap_id: int | None
    kategori_id: int | None
    kategori_adi: str
    kategori_silindi_mi: bool
    kategori_arsivli_mi: bool
    tur: IslemTuru
    kaynak: IslemKaynagi
    tutar_kurus: int
    tarih: str
    aciklama: str
    eksi_bakiye_uyari: bool
    asgari_alti_uyari: bool = False
    kredi_ekstre_id: int | None = None
    olusturma_zamani: str


class KategoriAylikToplamCikti(KamelModel):
    """E3 SQL SUM/GROUP BY ile hesaplanan tek kategori aylık toplamı."""

    kategori_id: int | None
    kategori_adi: str
    kategori_silindi_mi: bool
    kategori_arsivli_mi: bool
    tur: IslemTuru
    toplam_kurus: int


class AylikKategoriRaporCikti(KamelModel):
    """E3 aylık gelir/gider ve kategori bazlı harcama raporu."""

    ay: str
    toplam_gelir_kurus: int
    toplam_gider_kurus: int
    net_kurus: int
    kategoriler: list[KategoriAylikToplamCikti]


class GenelBakisCikti(KamelModel):
    """Genel Bakış panosu için seçili ay ve güncel varlık/borç birleşik özeti."""

    ay: str
    aylik_rapor: AylikKategoriRaporCikti
    hesap_ozeti: HesapOzetiCikti
    hesaplar: list[HesapCikti]
    butceler: list[ButceCikti]
    son_islemler: list[IslemCikti]


class KrediEkstreOlusturGirdi(KamelModel):
    """Kullanıcının kredi kartı dönem ekstresini elle girmesi için girdi şeması."""

    kredi_hesap_id: int = Field(gt=0)
    donem: str = Field(min_length=7, max_length=7)
    ekstre_borcu_kurus: int = Field(ge=0, le=AZAMI_TUTAR_KURUS)
    asgari_odeme_kurus: int = Field(ge=0, le=AZAMI_TUTAR_KURUS)
    son_odeme_tarihi: str = Field(min_length=10, max_length=10)
    aylik_faiz_orani_bp: int = Field(default=0, ge=0, le=AZAMI_FAIZ_ORANI_BP)

    @field_validator("donem")
    @classmethod
    def donem_kontrol(cls, deger: str) -> str:
        return ay_bicimini_dogrula(deger)

    @field_validator("son_odeme_tarihi")
    @classmethod
    def son_odeme_kontrol(cls, deger: str) -> str:
        return tarih_bicimini_dogrula(deger)

    @model_validator(mode="after")
    def asgari_borc_tutari_kontrol(self) -> "KrediEkstreOlusturGirdi":
        if self.asgari_odeme_kurus > self.ekstre_borcu_kurus:
            raise ValueError("Asgari ödeme tutarı ekstre borcundan büyük olamaz")
        return self


class KrediEkstreGuncelleGirdi(KamelModel):
    """Kredi kartı ekstresini güncelleme girdi şeması."""

    ekstre_borcu_kurus: int = Field(ge=0, le=AZAMI_TUTAR_KURUS)
    asgari_odeme_kurus: int = Field(ge=0, le=AZAMI_TUTAR_KURUS)
    son_odeme_tarihi: str = Field(min_length=10, max_length=10)
    aylik_faiz_orani_bp: int = Field(default=0, ge=0, le=AZAMI_FAIZ_ORANI_BP)

    @field_validator("son_odeme_tarihi")
    @classmethod
    def son_odeme_kontrol(cls, deger: str) -> str:
        return tarih_bicimini_dogrula(deger)

    @model_validator(mode="after")
    def asgari_borc_tutari_kontrol(self) -> "KrediEkstreGuncelleGirdi":
        if self.asgari_odeme_kurus > self.ekstre_borcu_kurus:
            raise ValueError("Asgari ödeme tutarı ekstre borcundan büyük olamaz")
        return self


class KrediEkstreCikti(KamelModel):
    """Kredi kartı ekstresi, ödeme durumu, limit ve devir faizi özeti."""

    id: int
    kredi_hesap_id: int
    kredi_hesap_adi: str
    donem: str
    ekstre_borcu_kurus: int
    asgari_odeme_kurus: int
    son_odeme_tarihi: str
    aylik_faiz_orani_bp: int
    odenen_kurus: int
    kalan_ekstre_borcu_kurus: int
    kalan_asgari_odeme_kurus: int
    devreden_borc_kurus: int
    uygulanan_faiz_kurus: int
    faiz_uygulandi_mi: bool
    guncel_kart_borcu_kurus: int
    kredi_limiti_kurus: int | None
    kredi_kullanim_yuzdesi: int | None
    asgari_tamamlandi_mi: bool
    tamamen_odendi_mi: bool
    asgari_alti_uyari: bool
    olusturma_zamani: str


class KrediEkstreDetayCikti(KamelModel):
    """Kredi kartı ekstresi ve bu ekstreye bağlı ödeme/faiz hareketleri."""

    ekstre: KrediEkstreCikti
    hareketler: list[IslemCikti]


class KrediOdemeGirdi(KamelModel):
    """Kredi kartı ekstresine nakit/banka hesabından ödeme yapma girdi şeması."""

    odeme_hesap_id: int = Field(gt=0)
    odeme_tipi: OdemeTipi
    tutar_kurus: int | None = Field(default=None, gt=0, le=AZAMI_TUTAR_KURUS)
    tarih: str = Field(min_length=10, max_length=10)
    aciklama: str = Field(default="", max_length=255)

    @field_validator("tarih")
    @classmethod
    def tarih_kontrol(cls, deger: str) -> str:
        return tarih_bicimini_dogrula(deger)

    @field_validator("aciklama")
    @classmethod
    def aciklama_temizle(cls, deger: str) -> str:
        return deger.strip()

    @model_validator(mode="after")
    def ozel_tutar_kontrol(self) -> "KrediOdemeGirdi":
        if self.odeme_tipi == "ozel" and self.tutar_kurus is None:
            raise ValueError("Özel ödeme seçildiğinde tutar girilmelidir")
        return self


class KrediOdemeCikti(KamelModel):
    """Kredi kartı ödeme sonucu (asgari altı uyarısı ve güncel bakiyelerle)."""

    ekstre: KrediEkstreCikti
    islem: IslemCikti
    odenen_tutar_kurus: int
    asgari_alti_uyari: bool
    uyari_mesaji: str | None = None
    odeme_hesap_guncel_bakiye_kurus: int
    kredi_kart_guncel_borc_kurus: int


class KrediFaizDevirCikti(KamelModel):
    """Dönem kalan borcunun sonraki döneme faizle devir sonucu."""

    ekstre: KrediEkstreCikti
    faiz_islemi: IslemCikti | None = None
    uygulanan_faiz_kurus: int
    devreden_borc_kurus: int
    mesaj: str


class CsvOnizlemeSatirCikti(KamelModel):
    """Banka ekstresi CSV önizlemesindeki tek satırın doğrulama sonucu."""

    satir_no: int
    durum: CsvSatirDurumu
    secilebilir_mi: bool
    nedenler: list[str]
    tarih: str | None = None
    tur: KategoriTuru | None = None
    tutar_kurus: int | None = None
    aciklama: str = ""
    kategori_id: int | None = None
    kategori_adi: str | None = None
    eslesen_islem_id: int | None = None
    ham_tarih: str = ""
    ham_tutar: str = ""
    ham_tur: str = ""
    ham_kategori: str = ""


class CsvOnizlemeCikti(KamelModel):
    """CSV sütun eşleştirme ve satır doğrulama önizleme yanıtı."""

    hesap_id: int
    hesap_adi: str
    hesap_turu: HesapTuru
    ayirici: str
    basliklar: list[str]
    toplam_satir: int
    aktarilabilir_sayisi: int
    supheli_tekrar_sayisi: int
    hatali_sayisi: int
    bilgi_notu: str | None = None
    satirlar: list[CsvOnizlemeSatirCikti]


class CsvAktarimSatirGirdi(KamelModel):
    """Kullanıcının önizlemeden seçip onayladığı tek CSV aktarım satırı."""

    satir_no: int = Field(ge=1)
    tarih: str = Field(min_length=10, max_length=10)
    tur: KategoriTuru
    tutar_kurus: int = Field(gt=0, le=AZAMI_TUTAR_KURUS)
    kategori_id: int = Field(gt=0)
    aciklama: str = Field(default="", max_length=255)

    @field_validator("tarih")
    @classmethod
    def tarih_kontrol(cls, deger: str) -> str:
        return tarih_bicimini_dogrula(deger)

    @field_validator("aciklama")
    @classmethod
    def aciklama_temizle(cls, deger: str) -> str:
        return deger.strip()


class CsvIceAktarGirdi(KamelModel):
    """Seçilen geçerli CSV satırlarını tek transaction'da kaydetme girdisi."""

    hesap_id: int = Field(gt=0)
    satirlar: list[CsvAktarimSatirGirdi] = Field(min_length=1, max_length=1000)


class CsvIceAktarCikti(KamelModel):
    """Atomik CSV içe aktarma sonucu."""

    eklenen_adet: int
    islemler: list[IslemCikti]
    mesaj: str


class TekrarlayanOlusturGirdi(KamelModel):
    """Aylık tekrarlayan işlem şablonu oluşturma girdisi."""

    hesap_id: int = Field(gt=0)
    kategori_id: int = Field(gt=0)
    tutar_kurus: int = Field(gt=0, le=AZAMI_TUTAR_KURUS)
    aciklama: str = Field(min_length=1, max_length=255)
    baslangic_tarihi: str = Field(min_length=10, max_length=10)
    siklik: TekrarSiklik = "aylik"

    @field_validator("aciklama")
    @classmethod
    def aciklama_kontrol(cls, deger: str) -> str:
        return _bosluk_temizle_ve_dogrula(deger, "Açıklama")

    @field_validator("baslangic_tarihi")
    @classmethod
    def baslangic_tarihi_kontrol(cls, deger: str) -> str:
        return tarih_bicimini_dogrula(deger)


class TekrarlayanGuncelleGirdi(KamelModel):
    """Tekrarlayan işlem şablonunu ve ödeme kaynağını güncelleme girdisi."""

    hesap_id: int = Field(gt=0)
    kategori_id: int = Field(gt=0)
    tutar_kurus: int = Field(gt=0, le=AZAMI_TUTAR_KURUS)
    aciklama: str = Field(min_length=1, max_length=255)
    baslangic_tarihi: str | None = Field(default=None, min_length=10, max_length=10)

    @field_validator("aciklama")
    @classmethod
    def aciklama_kontrol(cls, deger: str) -> str:
        return _bosluk_temizle_ve_dogrula(deger, "Açıklama")

    @field_validator("baslangic_tarihi")
    @classmethod
    def baslangic_tarihi_kontrol(cls, deger: str | None) -> str | None:
        if deger is None:
            return None
        return tarih_bicimini_dogrula(deger)


class TekrarlayanDurumGirdi(KamelModel):
    """Tekrarlayan işlem şablonunu duraklatma veya etkinleştirme girdisi."""

    aktif_mi: bool


class TekrarlayanDonemIslemGirdi(KamelModel):
    """Tekrarlayan işlem dönemi onaylama veya atlama isteği (idempotent dönem koruması)."""

    donem: str = Field(min_length=7, max_length=7)

    @field_validator("donem")
    @classmethod
    def donem_kontrol(cls, deger: str) -> str:
        return ay_bicimini_dogrula(deger)


class TekrarlayanCikti(KamelModel):
    """Tekrarlayan işlem şablonu yanıt şeması."""

    id: int
    hesap_id: int | None
    hesap_adi: str
    hesap_turu: HesapTuru | None
    hesap_arsivli_mi: bool
    kategori_id: int
    kategori_adi: str
    kategori_turu: KategoriTuru
    kategori_arsivli_mi: bool
    tutar_kurus: int
    aciklama: str
    siklik: TekrarSiklik
    baslangic_tarihi: str
    sonraki_tarih: str
    sonraki_donem: str
    aktif_mi: bool
    vadesi_geldi_mi: bool
    onaylanabilir_mi: bool
    engel_nedeni: str | None = None
    olusturma_zamani: str


class VadesiGelenTekrarlayanCikti(KamelModel):
    """Vadesi gelmiş ve kullanıcı onayı bekleyen tekrarlayan işlem bildirimi."""

    sablon_id: int
    donem: str
    vade_tarihi: str
    hesap_id: int | None
    hesap_adi: str
    hesap_turu: HesapTuru | None
    hesap_arsivli_mi: bool
    kategori_id: int
    kategori_adi: str
    kategori_turu: KategoriTuru
    kategori_arsivli_mi: bool
    tutar_kurus: int
    aciklama: str
    gecikmis_donem_sayisi: int
    onaylanabilir_mi: bool
    atlanabilir_mi: bool
    engel_nedeni: str | None = None


class TekrarlayanOnayCikti(KamelModel):
    """Tekrarlayan işlem döneminin onaylanarak kayda geçirilmesi sonucu."""

    sablon: TekrarlayanCikti
    islem: IslemCikti
    onaylanan_donem: str
    mesaj: str


class TekrarlayanAtlaCikti(KamelModel):
    """Tekrarlayan işlem döneminin finansal kayıt oluşturulmadan atlanması sonucu."""

    sablon: TekrarlayanCikti
    atlanan_donem: str
    mesaj: str
