"""Finans hesabı yönetimi ve sunucuda ortak bakiye hesabı servisi.

Tüm hesap türleri (`nakit`, `banka`, `kredi`) aynı temel formülle hesaplanır:
    guncel_bakiye = acilis_kurus + gelir - gider - giden_kredi_odemesi + gelen_kredi_odemesi

Kredi hesaplarında:
- `gider` (harcama) bakiyeyi düşürür ve negatif bakiye/borcu artırır
  (ör. 0,00 TL üzerine 1200,00 TL gider -> -1200,00 TL).
- `gelir` (geri ödeme/iade) bakiyeyi artırarak borcu azaltır
  (ör. -1200,00 TL üzerine 500,00 TL gelir -> -700,00 TL).
Eski veritabanlarından kalan `kredi_odemesi` satırları da bakiye etkisini
koruyacak şekilde kaynak hesaptan düşülür ve `karsi_hesap_id` hesabına eklenir.

Tüm sorgular oturumdaki `kullanici_id` ile süzülür; başka kullanıcıya ait bir
hesap istendiğinde bilgi sızdırmamak için 404 döndürülür.
"""

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session, joinedload

from app.modeller import (
    HesapCikti,
    HesapGuncelleGirdi,
    HesapIslemGecmisiCikti,
    HesapOlusturGirdi,
    HesapOzetiCikti,
)
from app.orm_modeller import HesapDB, IslemDB, TekrarlayanIslemDB
from app.servisler.rapor_servisi import hesap_etiketi_coz, kategori_etiketi_coz


class HesapServisi:
    """Kullanıcıya bağlı nakit, banka ve kredi hesaplarını yönetir."""

    def __init__(self, db: Session, kullanici_id: int) -> None:
        self.db = db
        self.kullanici_id = kullanici_id

    def _hesap_getir(self, hesap_id: int) -> HesapDB:
        hesap = self.db.get(HesapDB, hesap_id)
        if hesap is None or hesap.kullanici_id != self.kullanici_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Hesap bulunamadı",
            )
        return hesap

    def aktif_hesap_dogrula(self, hesap_id: int) -> HesapDB:
        """Hesabın oturumdaki kullanıcıya ait olduğunu doğrular (değilse 404)."""
        return self._hesap_getir(hesap_id)

    def _bakiye_ve_islem_sayisi_haritasi(
        self, hesaplar: list[HesapDB]
    ) -> dict[int, tuple[int, int]]:
        """Verilen hesaplar için `(guncel_bakiye_kurus, islem_sayisi)` döner."""
        if not hesaplar:
            return {}

        hesap_idleri = [h.id for h in hesaplar]

        birincil_satirlar = self.db.execute(
            select(
                IslemDB.hesap_id,
                IslemDB.tur,
                func.coalesce(func.sum(IslemDB.tutar_kurus), 0),
                func.count(IslemDB.id),
            )
            .where(
                IslemDB.kullanici_id == self.kullanici_id,
                IslemDB.hesap_id.in_(hesap_idleri),
            )
            .group_by(IslemDB.hesap_id, IslemDB.tur)
        ).all()

        birincil_toplam: dict[tuple[int, str], int] = {}
        islem_sayilari: dict[int, int] = {h_id: 0 for h_id in hesap_idleri}
        for hesap_id, tur, toplam, adet in birincil_satirlar:
            if hesap_id is None:
                continue
            birincil_toplam[(int(hesap_id), tur)] = int(toplam)
            islem_sayilari[int(hesap_id)] += int(adet)

        # Önceki sürümlerden kalan `kredi_odemesi` satırları `karsi_hesap_id`
        # üzerinden hedef kredi hesabının bakiyesini artırarak borcu azaltır.
        karsi_odeme_satirlar = self.db.execute(
            select(
                IslemDB.karsi_hesap_id,
                func.coalesce(func.sum(IslemDB.tutar_kurus), 0),
                func.count(IslemDB.id),
            )
            .where(
                IslemDB.kullanici_id == self.kullanici_id,
                IslemDB.tur == "kredi_odemesi",
                IslemDB.karsi_hesap_id.in_(hesap_idleri),
            )
            .group_by(IslemDB.karsi_hesap_id)
        ).all()

        gelen_kredi_odemesi: dict[int, int] = {}
        for karsi_id, toplam, adet in karsi_odeme_satirlar:
            if karsi_id is None:
                continue
            gelen_kredi_odemesi[int(karsi_id)] = int(toplam)
            islem_sayilari[int(karsi_id)] += int(adet)

        sonuc: dict[int, tuple[int, int]] = {}
        for hesap in hesaplar:
            gelir = birincil_toplam.get((hesap.id, "gelir"), 0)
            gider = birincil_toplam.get((hesap.id, "gider"), 0)
            giden_odeme = birincil_toplam.get((hesap.id, "kredi_odemesi"), 0)
            gelen_odeme = gelen_kredi_odemesi.get(hesap.id, 0)
            guncel = (
                hesap.acilis_kurus + gelir - gider - giden_odeme + gelen_odeme
            )
            sonuc[hesap.id] = (guncel, islem_sayilari.get(hesap.id, 0))

        return sonuc

    def _hesap_ciktisina_cevir(
        self, hesap: HesapDB, guncel_kurus: int, islem_sayisi: int
    ) -> HesapCikti:
        return HesapCikti(
            id=hesap.id,
            ad=hesap.ad,
            tur=hesap.tur,  # type: ignore[arg-type]
            acilis_kurus=hesap.acilis_kurus,
            guncel_bakiye_kurus=guncel_kurus,
            islem_sayisi=islem_sayisi,
            olusturma_zamani=hesap.olusturma_zamani,
        )

    def listele(self) -> list[HesapCikti]:
        hesaplar = (
            self.db.execute(
                select(HesapDB)
                .where(HesapDB.kullanici_id == self.kullanici_id)
                .order_by(HesapDB.id)
            )
            .scalars()
            .all()
        )
        harita = self._bakiye_ve_islem_sayisi_haritasi(hesaplar)
        return [
            self._hesap_ciktisina_cevir(hesap, *harita[hesap.id])
            for hesap in hesaplar
        ]

    def ozet_getir(self) -> HesapOzetiCikti:
        """Nakit/banka toplamı, kredi hesapları toplamı ve net bakiyeyi döner."""
        hesaplar = (
            self.db.execute(
                select(HesapDB).where(HesapDB.kullanici_id == self.kullanici_id)
            )
            .scalars()
            .all()
        )
        harita = self._bakiye_ve_islem_sayisi_haritasi(hesaplar)

        nakit_banka_toplam = 0
        kredi_toplam = 0
        for hesap in hesaplar:
            guncel_kurus, _ = harita[hesap.id]
            if hesap.tur == "kredi":
                kredi_toplam += guncel_kurus
            else:
                nakit_banka_toplam += guncel_kurus

        return HesapOzetiCikti(
            nakit_banka_toplam_kurus=nakit_banka_toplam,
            kredi_toplam_kurus=kredi_toplam,
            net_bakiye_kurus=nakit_banka_toplam + kredi_toplam,
            hesap_sayisi=len(hesaplar),
        )

    def detay_getir(self, hesap_id: int) -> HesapCikti:
        hesap = self._hesap_getir(hesap_id)
        harita = self._bakiye_ve_islem_sayisi_haritasi([hesap])
        return self._hesap_ciktisina_cevir(hesap, *harita[hesap.id])

    def olustur(self, veri: HesapOlusturGirdi) -> HesapCikti:
        hesap = HesapDB(
            kullanici_id=self.kullanici_id,
            ad=veri.ad,
            tur=veri.tur,
            acilis_kurus=veri.acilis_kurus,
            olusturma_zamani=datetime.now(timezone.utc).isoformat(),
        )
        self.db.add(hesap)
        self.db.commit()
        self.db.refresh(hesap)
        return self._hesap_ciktisina_cevir(hesap, hesap.acilis_kurus, 0)

    def guncelle(self, hesap_id: int, veri: HesapGuncelleGirdi) -> HesapCikti:
        hesap = self._hesap_getir(hesap_id)
        eski_ad = hesap.ad
        hesap.ad = veri.ad
        hesap.acilis_kurus = veri.acilis_kurus
        if eski_ad != veri.ad:
            self.db.execute(
                update(IslemDB)
                .where(IslemDB.hesap_id == hesap.id)
                .values(hesap_adi_anlik=veri.ad)
            )
            self.db.execute(
                update(TekrarlayanIslemDB)
                .where(TekrarlayanIslemDB.hesap_id == hesap.id)
                .values(hesap_adi_anlik=veri.ad)
            )
        self.db.commit()
        self.db.refresh(hesap)
        harita = self._bakiye_ve_islem_sayisi_haritasi([hesap])
        return self._hesap_ciktisina_cevir(hesap, *harita[hesap.id])

    def sil(self, hesap_id: int) -> None:
        """İşlem geçmişi veya tekrarlayan şablonu bulunmayan hesabı siler.

        Geçmiş aylık raporların ve bakiye toplamlarının bozulmasını önlemek
        için en az bir işlem veya tekrarlayan şablon bağlıysa 409 döner.
        """
        hesap = self._hesap_getir(hesap_id)

        bagli_islem = self.db.scalar(
            select(IslemDB.id)
            .where(
                IslemDB.kullanici_id == self.kullanici_id,
                or_(
                    IslemDB.hesap_id == hesap.id,
                    IslemDB.karsi_hesap_id == hesap.id,
                ),
            )
            .limit(1)
        )
        if bagli_islem is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="İşlem geçmişi bulunan finans hesabı silinemez; geçmiş raporların tutarlılığı için önce bağlı işlemleri kaldırın",
            )

        bagli_tekrarlayan = self.db.scalar(
            select(TekrarlayanIslemDB.id)
            .where(
                TekrarlayanIslemDB.kullanici_id == self.kullanici_id,
                TekrarlayanIslemDB.hesap_id == hesap.id,
            )
            .limit(1)
        )
        if bagli_tekrarlayan is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bu hesaba bağlı tekrarlayan işlem şablonu bulunduğu için silinemez; önce şablonun ödeme kaynağını değiştirin veya şablonu silin",
            )

        self.db.delete(hesap)
        self.db.commit()

    def gecmis_islemleri_listele(
        self, hesap_id: int
    ) -> list[HesapIslemGecmisiCikti]:
        """Hesaba ait işlem geçmişini yeniden eskiye döner."""
        hesap = self._hesap_getir(hesap_id)
        satirlar = (
            self.db.execute(
                select(IslemDB)
                .options(joinedload(IslemDB.hesap), joinedload(IslemDB.kategori))
                .where(
                    IslemDB.kullanici_id == self.kullanici_id,
                    or_(
                        IslemDB.hesap_id == hesap.id,
                        IslemDB.karsi_hesap_id == hesap.id,
                    ),
                )
                .order_by(IslemDB.tarih.desc(), IslemDB.id.desc())
            )
            .scalars()
            .all()
        )
        sonuc: list[HesapIslemGecmisiCikti] = []
        for s in satirlar:
            kategori_adi, silindi_mi = kategori_etiketi_coz(
                s.kategori_id, s.kategori, s.kategori_adi_anlik, islem_turu=s.tur
            )
            sonuc.append(
                HesapIslemGecmisiCikti(
                    id=s.id,
                    hesap_id=s.hesap_id,
                    hesap_adi=hesap_etiketi_coz(
                        s.hesap_id, s.hesap, s.hesap_adi_anlik
                    ),
                    karsi_hesap_id=s.karsi_hesap_id,
                    kategori_id=s.kategori_id,
                    kategori_adi=kategori_adi,
                    kategori_silindi_mi=silindi_mi,
                    tur=s.tur,  # type: ignore[arg-type]
                    kaynak=s.kaynak,  # type: ignore[arg-type]
                    tutar_kurus=s.tutar_kurus,
                    tarih=s.tarih,
                    aciklama=s.aciklama,
                    olusturma_zamani=s.olusturma_zamani,
                )
            )
        return sonuc
