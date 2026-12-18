"""E3 SQLAlchemy `func.sum` ve `group_by` ile tek sorguda aylık kategori raporu."""

import calendar

from fastapi import HTTPException, status
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.modeller import (
    AylikKategoriRaporCikti,
    GenelBakisCikti,
    KategoriAylikToplamCikti,
    ay_bicimini_dogrula,
)
from app.orm_modeller import HesapDB, IslemDB, KategoriDB


def hesap_etiketi_coz(
    hesap_id: int | None,
    hesap: HesapDB | None,
    hesap_adi_anlik: str | None,
) -> str:
    """İşlem veya geçmiş satırı için hesap adını (silinmişse anlık adıyla) çözer."""
    if hesap is not None:
        return hesap.ad
    anlik = (hesap_adi_anlik or "").strip()
    if hesap_id is None and anlik:
        return f"Silinmiş hesap: {anlik}"
    return "Silinmiş hesap"


def kategori_etiketi_coz(
    kategori_id: int | None,
    kategori: KategoriDB | None,
    kategori_adi_anlik: str | None,
    islem_turu: str | None = None,
) -> tuple[str, bool, bool]:
    """İşlem veya rapor satırı için kategori adı, silinme ve arşiv durumunu çözer."""
    if kategori is not None:
        return kategori.ad, False, kategori.arsivlendi_mi
    anlik = (kategori_adi_anlik or "").strip()
    if kategori_id is None and anlik:
        return f"Silinmiş kategori: {anlik}", True, False
    if kategori_id is None:
        if islem_turu == "kredi_faizi":
            return "Kredi Faizi", False, False
        if islem_turu == "kredi_odemesi":
            return "Kredi Ödemesi", False, False
        return "Kategori yok", False, False
    return "Silinmiş kategori", True, False


class RaporServisi:
    """Kullanıcıya özel aylık harcama ve gelir raporlarını tek SQL sorgusuyla üretir."""

    def __init__(self, db: Session, kullanici_id: int) -> None:
        self.db = db
        self.kullanici_id = kullanici_id

    def aylik_kategori_toplamlari(self, ay: str) -> AylikKategoriRaporCikti:
        try:
            gecerli_ay = ay_bicimini_dogrula(ay)
        except ValueError as err:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(err),
            ) from None

        # E3: Tüm aylık kategori toplamları tek SQL SUM/GROUP BY sorgusuyla
        # hesaplanır; kredi ödemesi gider sayılmaması için hariç tutulur.
        # Kategori bağlantısı mevcutken anlık ada göre bölünmeyi önlemek için
        # yalnızca kategori_id NULL olduğunda kategori_adi_anlik gruplanır.
        anlik_ad_grubu = case(
            (IslemDB.kategori_id.is_(None), IslemDB.kategori_adi_anlik),
            else_=None,
        )
        satirlar = self.db.execute(
            select(
                IslemDB.kategori_id,
                KategoriDB.ad,
                KategoriDB.arsivlendi_mi,
                anlik_ad_grubu,
                IslemDB.tur,
                func.coalesce(func.sum(IslemDB.tutar_kurus), 0),
            )
            .outerjoin(KategoriDB, KategoriDB.id == IslemDB.kategori_id)
            .where(
                IslemDB.kullanici_id == self.kullanici_id,
                IslemDB.tarih >= f"{gecerli_ay}-01",
                IslemDB.tarih <= f"{gecerli_ay}-31",
                IslemDB.tur != "kredi_odemesi",
            )
            .group_by(
                IslemDB.kategori_id,
                KategoriDB.ad,
                KategoriDB.arsivlendi_mi,
                anlik_ad_grubu,
                IslemDB.tur,
            )
        ).all()

        toplam_gelir = 0
        toplam_gider = 0
        kategoriler: list[KategoriAylikToplamCikti] = []

        for kat_id, kat_ad, arsivli_mi, anlik_ad, tur, toplam in satirlar:
            toplam_kurus = int(toplam)
            if tur == "gelir":
                toplam_gelir += toplam_kurus
            else:
                toplam_gider += toplam_kurus

            if kat_ad is not None:
                etiket = kat_ad
                silindi_mi = False
                arsiv_durum = bool(arsivli_mi)
            elif kat_id is None and (anlik_ad or "").strip():
                etiket = f"Silinmiş kategori: {anlik_ad.strip()}"
                silindi_mi = True
                arsiv_durum = False
            else:
                etiket = "Kredi Faizi" if tur == "kredi_faizi" else "Kategori yok"
                silindi_mi = False
                arsiv_durum = False

            kategoriler.append(
                KategoriAylikToplamCikti(
                    kategori_id=kat_id,
                    kategori_adi=etiket,
                    kategori_silindi_mi=silindi_mi,
                    kategori_arsivli_mi=arsiv_durum,
                    tur=tur,  # type: ignore[arg-type]
                    toplam_kurus=toplam_kurus,
                )
            )

        kategoriler.sort(key=lambda k: (-k.toplam_kurus, k.kategori_adi))
        return AylikKategoriRaporCikti(
            ay=gecerli_ay,
            toplam_gelir_kurus=toplam_gelir,
            toplam_gider_kurus=toplam_gider,
            net_kurus=toplam_gelir - toplam_gider,
            kategoriler=kategoriler,
        )

    def genel_bakis_getir(self, ay: str) -> GenelBakisCikti:
        """Seçili aya ait gelir/gider/bütçe/son işlemler ile güncel bakiye özetini döner.

        Güncel nakit/banka toplamı, kredi borcu ve net bakiye ay seçiminden bağımsızdır;
        eksi bakiye net hesaplamada yalnızca bir kez düşülür.
        """
        try:
            gecerli_ay = ay_bicimini_dogrula(ay)
        except ValueError as err:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(err),
            ) from None

        from app.servisler.butce_servisi import ButceServisi
        from app.servisler.hesap_servisi import HesapServisi
        from app.servisler.islem_servisi import IslemServisi

        hesap_servisi = HesapServisi(self.db, self.kullanici_id)
        hesap_ozeti = hesap_servisi.ozet_getir()
        hesaplar = hesap_servisi.listele(durum="aktif")
        aylik_rapor = self.aylik_kategori_toplamlari(gecerli_ay)
        butceler = ButceServisi(self.db, self.kullanici_id).listele(gecerli_ay)
        yil = int(gecerli_ay[:4])
        ay_sayi = int(gecerli_ay[5:])
        son_gun = calendar.monthrange(yil, ay_sayi)[1]
        son_islemler, _ = IslemServisi(self.db, self.kullanici_id).listele(
            baslangic=f"{gecerli_ay}-01",
            bitis=f"{gecerli_ay}-{son_gun:02d}",
            sayfa=1,
            boyut=5,
        )

        return GenelBakisCikti(
            ay=gecerli_ay,
            aylik_rapor=aylik_rapor,
            hesap_ozeti=hesap_ozeti,
            hesaplar=hesaplar,
            butceler=butceler,
            son_islemler=son_islemler,
        )
