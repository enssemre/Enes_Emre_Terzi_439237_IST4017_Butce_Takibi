"""Pydantic 2 istek ve yanıt şemaları.

Python tarafında `snake_case` yazılan alanlar `KamelModel` taban sınıfı sayesinde
JSON sözleşmesinde otomatik olarak `camelCase` biçimine dönüştürülür. OAuth2
standardı gereği yalnızca `Token` modeli `snake_case` alan adlarını korur.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.alias_generators import to_camel

RolTuru = Literal["kullanici", "yonetici"]
HesapTuru = Literal["nakit", "banka", "kredi"]
KategoriTuru = Literal["gelir", "gider"]
IslemTuru = Literal["gelir", "gider", "kredi_odemesi", "kredi_faizi"]
IslemKaynagi = Literal["elle", "csv", "tekrarlayan", "kredi_odeme", "kredi_faiz"]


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
    hesap_id: int
    karsi_hesap_id: int | None
    kategori_id: int | None
    tur: IslemTuru
    kaynak: IslemKaynagi
    tutar_kurus: int
    tarih: str
    aciklama: str
    olusturma_zamani: str
