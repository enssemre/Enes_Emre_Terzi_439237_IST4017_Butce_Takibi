"""SQLAlchemy 2 ORM modelleri — veritabanı tabloları, ilişkiler ve kısıtlar.

Bu sınıflar `app/modeller.py` içindeki Pydantic girdi/çıktı modellerinden ayrıdır.
Tüm parasal değerler kayan nokta yuvarlama hatasını önlemek için kuruş cinsinden
tamsayı (`int`) olarak saklanır; tarih alanları ISO 8601 metni olarak tutulur.
"""

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.veritabani import Base


class KullaniciDB(Base):
    """Sistem kullanıcısı (`kullanici` veya `yonetici`).

    Proje kararı gereği kayıt sırasında e-posta alınmaz; ad, soyad, kullanıcı adı
    ve `bcrypt` ile özetlenmiş şifre saklanır. E1 uygulama yorumu gereği kullanıcı
    profili silindiğinde tüm bağlı kişisel veriler cascade ile kalıcı silinir.
    """

    __tablename__ = "kullanicilar"

    id: Mapped[int] = mapped_column(primary_key=True)
    kullanici_adi: Mapped[str] = mapped_column(String(50), unique=True)
    ad: Mapped[str] = mapped_column(String(80))
    soyad: Mapped[str] = mapped_column(String(80))
    sifre_ozeti: Mapped[str] = mapped_column(String(255))
    rol: Mapped[str] = mapped_column(String(20), default="kullanici")
    olusturma_zamani: Mapped[str] = mapped_column(String(40))
    guncelleme_zamani: Mapped[str] = mapped_column(String(40))

    hesaplar: Mapped[list["HesapDB"]] = relationship(
        back_populates="kullanici", cascade="all, delete-orphan"
    )
    kategoriler: Mapped[list["KategoriDB"]] = relationship(
        back_populates="kullanici", cascade="all, delete-orphan"
    )
    islemler: Mapped[list["IslemDB"]] = relationship(
        back_populates="kullanici", cascade="all, delete-orphan"
    )
    butceler: Mapped[list["ButceDB"]] = relationship(
        back_populates="kullanici", cascade="all, delete-orphan"
    )
    kredi_ekstreleri: Mapped[list["KrediEkstresiDB"]] = relationship(
        back_populates="kullanici", cascade="all, delete-orphan"
    )
    tekrarlayan_islemler: Mapped[list["TekrarlayanIslemDB"]] = relationship(
        back_populates="kullanici", cascade="all, delete-orphan"
    )


class HesapDB(Base):
    """Kullanıcıya ait nakit, banka veya kredi finans hesabı."""

    __tablename__ = "hesaplar"

    id: Mapped[int] = mapped_column(primary_key=True)
    kullanici_id: Mapped[int] = mapped_column(
        ForeignKey("kullanicilar.id", ondelete="CASCADE")
    )
    ad: Mapped[str] = mapped_column(String(100))
    tur: Mapped[str] = mapped_column(String(20))
    acilis_kurus: Mapped[int] = mapped_column(default=0)
    kredi_limiti_kurus: Mapped[int | None] = mapped_column(default=None)
    arsivlendi_mi: Mapped[bool] = mapped_column(default=False)
    arsivlenme_zamani: Mapped[str | None] = mapped_column(String(40), default=None)
    kalici_silme_zamani: Mapped[str | None] = mapped_column(String(40), default=None)
    olusturma_zamani: Mapped[str] = mapped_column(String(40))

    kullanici: Mapped["KullaniciDB"] = relationship(back_populates="hesaplar")
    islemler: Mapped[list["IslemDB"]] = relationship(
        back_populates="hesap",
        foreign_keys="[IslemDB.hesap_id]",
        passive_deletes=True,
    )
    karsi_islemler: Mapped[list["IslemDB"]] = relationship(
        back_populates="karsi_hesap",
        foreign_keys="[IslemDB.karsi_hesap_id]",
    )
    kredi_ekstreleri: Mapped[list["KrediEkstresiDB"]] = relationship(
        back_populates="kredi_hesap", cascade="all, delete-orphan"
    )
    tekrarlayan_islemler: Mapped[list["TekrarlayanIslemDB"]] = relationship(
        back_populates="hesap", cascade="all, delete-orphan"
    )


class KategoriDB(Base):
    """Gelir veya gider kategorisi.

    `kullanici_id` NULL ise yönetici tarafından yönetilen sistem varsayılan
    kategorisidir; dolu ise ilgili kullanıcıya özeldir ve silindiğinde 30 gün
    arşivlenir.
    """

    __tablename__ = "kategoriler"

    id: Mapped[int] = mapped_column(primary_key=True)
    kullanici_id: Mapped[int | None] = mapped_column(
        ForeignKey("kullanicilar.id", ondelete="CASCADE"), default=None
    )
    ad: Mapped[str] = mapped_column(String(80))
    tur: Mapped[str] = mapped_column(String(20))
    arsivlendi_mi: Mapped[bool] = mapped_column(default=False)
    arsivlenme_zamani: Mapped[str | None] = mapped_column(String(40), default=None)
    kalici_silme_zamani: Mapped[str | None] = mapped_column(String(40), default=None)
    olusturma_zamani: Mapped[str] = mapped_column(String(40))

    kullanici: Mapped["KullaniciDB | None"] = relationship(back_populates="kategoriler")
    islemler: Mapped[list["IslemDB"]] = relationship(
        back_populates="kategori", passive_deletes=True
    )
    butceler: Mapped[list["ButceDB"]] = relationship(
        back_populates="kategori", cascade="all, delete-orphan"
    )
    tekrarlayan_islemler: Mapped[list["TekrarlayanIslemDB"]] = relationship(
        back_populates="kategori", cascade="all, delete-orphan"
    )


# Varsayılan (kullanici_id IS NULL) kategorilerde aynı (ad, tur) tekrarını engeller.
Index(
    "ux_kategoriler_varsayilan_ad_tur",
    KategoriDB.ad,
    KategoriDB.tur,
    unique=True,
    sqlite_where=(KategoriDB.kullanici_id.is_(None)),
)

# Kullanıcıya özel aktif kategorilerde aynı (kullanici_id, ad, tur) tekrarını engeller;
# arşivlenen kategori adı yeniden oluşturulabilsin diye kısmi indeks kullanılır.
Index(
    "ux_kategoriler_kullanici_aktif_ad_tur",
    KategoriDB.kullanici_id,
    KategoriDB.ad,
    KategoriDB.tur,
    unique=True,
    sqlite_where=(
        (KategoriDB.kullanici_id.is_not(None)) & (KategoriDB.arsivlendi_mi.is_(False))
    ),
)


class IslemDB(Base):
    """Gelir, gider, kredi borcu ödemesi ve dönem kredi faizi hareketleri.

    `tur` alanı kredi ödemesini (`kredi_odemesi`) giderden (`gider`) ayırarak kredi
    ödemesinin aylık gider raporunda ikinci kez sayılmasını önler. Dönem kredi
    faizi ise `kredi_faizi` türüyle aylık gider raporunda ayrı kalem olarak
    toplam gidere bir kez eklenebilir.
    """

    __tablename__ = "islemler"
    __table_args__ = (
        CheckConstraint("tutar_kurus > 0", name="ck_islemler_tutar_pozitif"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    kullanici_id: Mapped[int] = mapped_column(
        ForeignKey("kullanicilar.id", ondelete="CASCADE")
    )
    hesap_id: Mapped[int | None] = mapped_column(
        ForeignKey("hesaplar.id", ondelete="SET NULL"), default=None
    )
    hesap_adi_anlik: Mapped[str | None] = mapped_column(
        String(100), default=None
    )
    karsi_hesap_id: Mapped[int | None] = mapped_column(
        ForeignKey("hesaplar.id", ondelete="SET NULL"), default=None
    )
    kategori_id: Mapped[int | None] = mapped_column(
        ForeignKey("kategoriler.id", ondelete="SET NULL"), default=None
    )
    kategori_adi_anlik: Mapped[str | None] = mapped_column(
        String(80), default=None
    )
    tur: Mapped[str] = mapped_column(String(20))
    kaynak: Mapped[str] = mapped_column(String(20), default="elle")
    tutar_kurus: Mapped[int]
    tarih: Mapped[str] = mapped_column(String(10))
    aciklama: Mapped[str] = mapped_column(String(255), default="")
    asgari_alti_uyari: Mapped[bool] = mapped_column(default=False)
    eksi_bakiye_uyari: Mapped[bool] = mapped_column(default=False)
    tekrarlayan_islem_id: Mapped[int | None] = mapped_column(
        ForeignKey("tekrarlayan_islemler.id", ondelete="SET NULL"), default=None
    )
    tekrar_donemi: Mapped[str | None] = mapped_column(String(10), default=None)
    kredi_ekstre_id: Mapped[int | None] = mapped_column(
        ForeignKey("kredi_ekstreleri.id", ondelete="SET NULL"), default=None
    )
    olusturma_zamani: Mapped[str] = mapped_column(String(40))

    kullanici: Mapped["KullaniciDB"] = relationship(back_populates="islemler")
    hesap: Mapped["HesapDB | None"] = relationship(
        back_populates="islemler", foreign_keys=[hesap_id]
    )
    karsi_hesap: Mapped["HesapDB | None"] = relationship(
        back_populates="karsi_islemler", foreign_keys=[karsi_hesap_id]
    )
    kategori: Mapped["KategoriDB | None"] = relationship(back_populates="islemler")
    kredi_ekstre: Mapped["KrediEkstresiDB | None"] = relationship(
        back_populates="islemler"
    )
    tekrarlayan_islem: Mapped["TekrarlayanIslemDB | None"] = relationship(
        back_populates="olusan_islemler"
    )


# Aynı tekrarlayan işlem şablonunun aynı dönem için ikinci kez onaylanıp
# oluşturulmasını veritabanı düzeyinde engeller.
Index(
    "ux_islemler_tekrarlayan_donem",
    IslemDB.tekrarlayan_islem_id,
    IslemDB.tekrar_donemi,
    unique=True,
    sqlite_where=(IslemDB.tekrarlayan_islem_id.is_not(None)),
)

# Aynı kredi kartı ekstre dönemine ikinci kez devir faizi (`kredi_faizi`)
# işlenmesini veritabanı düzeyinde engeller.
Index(
    "ux_islemler_kredi_faiz_ekstre",
    IslemDB.kredi_ekstre_id,
    unique=True,
    sqlite_where=(
        (IslemDB.tur == "kredi_faizi") & (IslemDB.kredi_ekstre_id.is_not(None))
    ),
)


class ButceDB(Base):
    """Gider kategorisi için aylık bütçe sınırı (E3 bileşik UniqueConstraint ile)."""

    __tablename__ = "butceler"
    __table_args__ = (
        CheckConstraint("sinir_kurus > 0", name="ck_butceler_sinir_pozitif"),
        UniqueConstraint(
            "kullanici_id",
            "kategori_id",
            "ay",
            name="uq_butce_kullanici_kategori_ay",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    kullanici_id: Mapped[int] = mapped_column(
        ForeignKey("kullanicilar.id", ondelete="CASCADE")
    )
    kategori_id: Mapped[int] = mapped_column(
        ForeignKey("kategoriler.id", ondelete="CASCADE")
    )
    ay: Mapped[str] = mapped_column(String(7))
    sinir_kurus: Mapped[int]
    olusturma_zamani: Mapped[str] = mapped_column(String(40))

    kullanici: Mapped["KullaniciDB"] = relationship(back_populates="butceler")
    kategori: Mapped["KategoriDB"] = relationship(back_populates="butceler")


class KrediEkstresiDB(Base):
    """Kredi kartı dönemi ekstre, asgari ödeme, ödeme ve faiz devri kaydı.

    `(kredi_hesap_id, donem)` bileşik tekilliği aynı dönem tekrar düzenlense bile
    mükerrer faiz uygulanmasını engeller.
    """

    __tablename__ = "kredi_ekstreleri"
    __table_args__ = (
        CheckConstraint(
            "ekstre_borcu_kurus >= 0",
            name="ck_kredi_ekstre_borc_negatif_olamaz",
        ),
        CheckConstraint(
            "asgari_odeme_kurus >= 0",
            name="ck_kredi_ekstre_asgari_negatif_olamaz",
        ),
        CheckConstraint(
            "aylik_faiz_orani_bp >= 0",
            name="ck_kredi_ekstre_faiz_negatif_olamaz",
        ),
        CheckConstraint(
            "odenen_kurus >= 0",
            name="ck_kredi_ekstre_odenen_negatif_olamaz",
        ),
        UniqueConstraint(
            "kredi_hesap_id",
            "donem",
            name="uq_kredi_ekstre_donem",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    kullanici_id: Mapped[int] = mapped_column(
        ForeignKey("kullanicilar.id", ondelete="CASCADE")
    )
    kredi_hesap_id: Mapped[int] = mapped_column(
        ForeignKey("hesaplar.id", ondelete="CASCADE")
    )
    donem: Mapped[str] = mapped_column(String(7))
    ekstre_borcu_kurus: Mapped[int]
    asgari_odeme_kurus: Mapped[int]
    son_odeme_tarihi: Mapped[str] = mapped_column(String(10))
    aylik_faiz_orani_bp: Mapped[int]
    odenen_kurus: Mapped[int] = mapped_column(default=0)
    devreden_borc_kurus: Mapped[int] = mapped_column(default=0)
    uygulanan_faiz_kurus: Mapped[int] = mapped_column(default=0)
    faiz_uygulandi_mi: Mapped[bool] = mapped_column(default=False)
    olusturma_zamani: Mapped[str] = mapped_column(String(40))

    kullanici: Mapped["KullaniciDB"] = relationship(back_populates="kredi_ekstreleri")
    kredi_hesap: Mapped["HesapDB"] = relationship(back_populates="kredi_ekstreleri")
    islemler: Mapped[list["IslemDB"]] = relationship(
        back_populates="kredi_ekstre", passive_deletes=True
    )


class TekrarlayanIslemDB(Base):
    """Kira/abonelik gibi periyodik işlem şablonu (E5)."""

    __tablename__ = "tekrarlayan_islemler"
    __table_args__ = (
        CheckConstraint("tutar_kurus > 0", name="ck_tekrarlayan_tutar_pozitif"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    kullanici_id: Mapped[int] = mapped_column(
        ForeignKey("kullanicilar.id", ondelete="CASCADE")
    )
    hesap_id: Mapped[int | None] = mapped_column(
        ForeignKey("hesaplar.id", ondelete="SET NULL"), default=None
    )
    hesap_adi_anlik: Mapped[str | None] = mapped_column(
        String(100), default=None
    )
    kategori_id: Mapped[int] = mapped_column(
        ForeignKey("kategoriler.id", ondelete="CASCADE")
    )
    tutar_kurus: Mapped[int]
    aciklama: Mapped[str] = mapped_column(String(255), default="")
    siklik: Mapped[str] = mapped_column(String(20), default="aylik")
    baslangic_tarihi: Mapped[str] = mapped_column(String(10))
    sonraki_tarih: Mapped[str] = mapped_column(String(10))
    aktif_mi: Mapped[bool] = mapped_column(default=True)
    olusturma_zamani: Mapped[str] = mapped_column(String(40))

    kullanici: Mapped["KullaniciDB"] = relationship(
        back_populates="tekrarlayan_islemler"
    )
    hesap: Mapped["HesapDB | None"] = relationship(back_populates="tekrarlayan_islemler")
    kategori: Mapped["KategoriDB"] = relationship(back_populates="tekrarlayan_islemler")
    olusan_islemler: Mapped[list["IslemDB"]] = relationship(
        back_populates="tekrarlayan_islem"
    )
    donem_kayitlari: Mapped[list["TekrarlayanDonemKaydiDB"]] = relationship(
        back_populates="tekrarlayan_islem", cascade="all, delete-orphan"
    )


class TekrarlayanDonemKaydiDB(Base):
    """Tekrarlayan işlem şablonunun onaylanan veya atlanan dönem kayıtları (E5).

    `(tekrarlayan_islem_id, donem)` bileşik UniqueConstraint'i, hem onaylanan
    hem de işlem üretilmeden atlanan dönemler için aynı şablon ve dönemin
    ikinci kez işlenmesini veritabanı düzeyinde engeller.
    """

    __tablename__ = "tekrarlayan_donem_kayitlari"
    __table_args__ = (
        UniqueConstraint(
            "tekrarlayan_islem_id",
            "donem",
            name="uq_tekrarlayan_donem_kaydi",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    kullanici_id: Mapped[int] = mapped_column(
        ForeignKey("kullanicilar.id", ondelete="CASCADE")
    )
    tekrarlayan_islem_id: Mapped[int] = mapped_column(
        ForeignKey("tekrarlayan_islemler.id", ondelete="CASCADE")
    )
    donem: Mapped[str] = mapped_column(String(7))
    durum: Mapped[str] = mapped_column(String(20))
    islem_id: Mapped[int | None] = mapped_column(
        ForeignKey("islemler.id", ondelete="SET NULL"), default=None
    )
    olusturma_zamani: Mapped[str] = mapped_column(String(40))

    tekrarlayan_islem: Mapped["TekrarlayanIslemDB"] = relationship(
        back_populates="donem_kayitlari"
    )
