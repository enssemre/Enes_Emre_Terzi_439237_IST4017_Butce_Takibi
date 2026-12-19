"""Finans hesabı yönetimi, sunucu bakiye hesabı ve 30 günlük arşiv servisi.

Tüm sorgular oturumdaki `kullanici_id` ile süzülür; başka kullanıcıya ait bir
hesap istendiğinde bilgi sızdırmamak için 404 döndürülür.
"""

from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session, joinedload

from app.modeller import (
    HesapCikti,
    HesapGuncelleGirdi,
    HesapIslemGecmisiCikti,
    HesapOlusturGirdi,
    HesapOzetiCikti,
    TopluArsivleCikti,
    TopluArsivleGirdi,
)
from app.orm_modeller import HesapDB, IslemDB, KrediEkstresiDB, TekrarlayanIslemDB
from app.servisler.arsiv_servisi import (
    arsiv_zamanlari_hesapla,
    suresi_dolan_arsivleri_temizle,
)
from app.servisler.rapor_servisi import hesap_etiketi_coz, kategori_etiketi_coz

HesapDurumFiltresi = Literal["aktif", "arsiv", "tumu"]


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
        """Arşivlenmiş hesapla yeni işlem yapılmasını 409 ile engeller."""
        hesap = self._hesap_getir(hesap_id)
        if hesap.arsivlendi_mi:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Arşivlenmiş hesapla yeni işlem yapılamaz",
            )
        return hesap

    def _bakiye_haritasi_hesapla(
        self, hesaplar: list[HesapDB]
    ) -> dict[int, tuple[int, int]]:
        """Tüm verilen hesaplar için güncel bakiye ve borç tutarlarını kuruş olarak hesaplar."""
        if not hesaplar:
            return {}

        hesap_idleri = [h.id for h in hesaplar]

        # Birincil hesap hareketleri tek sorguda toplanır.
        birincil_satirlar = self.db.execute(
            select(
                IslemDB.hesap_id,
                IslemDB.tur,
                func.coalesce(func.sum(IslemDB.tutar_kurus), 0),
            )
            .where(
                IslemDB.kullanici_id == self.kullanici_id,
                IslemDB.hesap_id.in_(hesap_idleri),
            )
            .group_by(IslemDB.hesap_id, IslemDB.tur)
        ).all()

        birincil_toplam: dict[tuple[int, str], int] = {
            (hesap_id, tur): int(toplam)
            for hesap_id, tur, toplam in birincil_satirlar
        }

        # Kredi kartına yapılan borç ödemeleri karsi_hesap_id üzerinden kart borcunu düşürür.
        karsi_odeme_satirlar = self.db.execute(
            select(
                IslemDB.karsi_hesap_id,
                func.coalesce(func.sum(IslemDB.tutar_kurus), 0),
            )
            .where(
                IslemDB.kullanici_id == self.kullanici_id,
                IslemDB.tur == "kredi_odemesi",
                IslemDB.karsi_hesap_id.in_(hesap_idleri),
            )
            .group_by(IslemDB.karsi_hesap_id)
        ).all()

        kredi_odenen_toplam: dict[int, int] = {
            int(karsi_id): int(toplam)
            for karsi_id, toplam in karsi_odeme_satirlar
            if karsi_id is not None
        }

        sonuc: dict[int, tuple[int, int]] = {}
        for hesap in hesaplar:
            if hesap.tur == "kredi":
                gider = birincil_toplam.get((hesap.id, "gider"), 0)
                faiz = birincil_toplam.get((hesap.id, "kredi_faizi"), 0)
                odenen = kredi_odenen_toplam.get(hesap.id, 0)
                borc = max(0, hesap.acilis_kurus + gider + faiz - odenen)
                sonuc[hesap.id] = (-borc, borc)
            else:
                gelir = birincil_toplam.get((hesap.id, "gelir"), 0)
                gider = birincil_toplam.get((hesap.id, "gider"), 0)
                kredi_odemesi = birincil_toplam.get((hesap.id, "kredi_odemesi"), 0)
                guncel = hesap.acilis_kurus + gelir - gider - kredi_odemesi
                borc = abs(guncel) if guncel < 0 else 0
                sonuc[hesap.id] = (guncel, borc)

        return sonuc

    def _hesap_ciktisina_cevir(
        self, hesap: HesapDB, guncel_kurus: int, borc_kurus: int
    ) -> HesapCikti:
        eksi_bakiye_mi = hesap.tur in ("nakit", "banka") and guncel_kurus < 0
        if (
            hesap.tur == "kredi"
            and hesap.kredi_limiti_kurus is not None
            and hesap.kredi_limiti_kurus > 0
        ):
            kullanim_yuzdesi: int | None = (
                borc_kurus * 100
            ) // hesap.kredi_limiti_kurus
        else:
            kullanim_yuzdesi = None

        return HesapCikti(
            id=hesap.id,
            ad=hesap.ad,
            tur=hesap.tur,  # type: ignore[arg-type]
            acilis_kurus=hesap.acilis_kurus,
            guncel_bakiye_kurus=guncel_kurus,
            borc_kurus=borc_kurus,
            eksi_bakiye_mi=eksi_bakiye_mi,
            kredi_limiti_kurus=hesap.kredi_limiti_kurus,
            kredi_kullanim_yuzdesi=kullanim_yuzdesi,
            arsivlendi_mi=hesap.arsivlendi_mi,
            arsivlenme_zamani=hesap.arsivlenme_zamani,
            kalici_silme_zamani=hesap.kalici_silme_zamani,
            olusturma_zamani=hesap.olusturma_zamani,
        )

    def listele(
        self,
        durum: HesapDurumFiltresi = "aktif",
        simdi: datetime | None = None,
    ) -> list[HesapCikti]:
        suresi_dolan_arsivleri_temizle(self.db, self.kullanici_id, simdi=simdi)

        stmt = select(HesapDB).where(HesapDB.kullanici_id == self.kullanici_id)
        if durum == "aktif":
            stmt = stmt.where(HesapDB.arsivlendi_mi.is_(False))
        elif durum == "arsiv":
            stmt = stmt.where(HesapDB.arsivlendi_mi.is_(True))

        hesaplar = self.db.execute(stmt.order_by(HesapDB.id)).scalars().all()
        bakiyeler = self._bakiye_haritasi_hesapla(hesaplar)
        return [
            self._hesap_ciktisina_cevir(hesap, *bakiyeler[hesap.id])
            for hesap in hesaplar
        ]

    def ozet_getir(self, simdi: datetime | None = None) -> HesapOzetiCikti:
        """Nakit/banka varlıkları, eksi bakiye borçları, kredi borcu ve net bakiyeyi döner."""
        suresi_dolan_arsivleri_temizle(self.db, self.kullanici_id, simdi=simdi)
        hesaplar = (
            self.db.execute(
                select(HesapDB).where(HesapDB.kullanici_id == self.kullanici_id)
            )
            .scalars()
            .all()
        )
        bakiyeler = self._bakiye_haritasi_hesapla(hesaplar)

        nakit_banka_toplam = 0
        eksi_bakiye_borc = 0
        kredi_borcu = 0
        aktif_sayisi = 0
        arsivli_sayisi = 0

        for hesap in hesaplar:
            if hesap.arsivlendi_mi:
                arsivli_sayisi += 1
                continue
            aktif_sayisi += 1
            guncel_kurus, borc_kurus = bakiyeler[hesap.id]
            if hesap.tur == "kredi":
                kredi_borcu += borc_kurus
            else:
                nakit_banka_toplam += guncel_kurus
                eksi_bakiye_borc += borc_kurus

        return HesapOzetiCikti(
            nakit_banka_toplam_kurus=nakit_banka_toplam,
            eksi_bakiye_borc_kurus=eksi_bakiye_borc,
            kredi_borcu_kurus=kredi_borcu,
            net_bakiye_kurus=nakit_banka_toplam - kredi_borcu,
            aktif_hesap_sayisi=aktif_sayisi,
            arsivli_hesap_sayisi=arsivli_sayisi,
        )

    def detay_getir(
        self, hesap_id: int, simdi: datetime | None = None
    ) -> HesapCikti:
        suresi_dolan_arsivleri_temizle(self.db, self.kullanici_id, simdi=simdi)
        hesap = self._hesap_getir(hesap_id)
        bakiyeler = self._bakiye_haritasi_hesapla([hesap])
        return self._hesap_ciktisina_cevir(hesap, *bakiyeler[hesap.id])

    def olustur(self, veri: HesapOlusturGirdi) -> HesapCikti:
        hesap = HesapDB(
            kullanici_id=self.kullanici_id,
            ad=veri.ad,
            tur=veri.tur,
            acilis_kurus=veri.acilis_kurus,
            kredi_limiti_kurus=veri.kredi_limiti_kurus,
            olusturma_zamani=datetime.now(timezone.utc).isoformat(),
        )
        self.db.add(hesap)
        self.db.commit()
        self.db.refresh(hesap)
        bakiyeler = self._bakiye_haritasi_hesapla([hesap])
        return self._hesap_ciktisina_cevir(hesap, *bakiyeler[hesap.id])

    def kredi_borclanma_alt_siniri_dogrula(
        self,
        kredi_hesap: HesapDB,
        *,
        yeni_acilis_kurus: int | None = None,
        gider_fark_kurus: int = 0,
    ) -> None:
        """Kredi kartı açılış/harcama azalışlarının ödeme ve açık ekstreleri bozmasını engeller."""
        birincil = self.db.execute(
            select(
                IslemDB.tur,
                func.coalesce(func.sum(IslemDB.tutar_kurus), 0),
            )
            .where(
                IslemDB.kullanici_id == self.kullanici_id,
                IslemDB.hesap_id == kredi_hesap.id,
            )
            .group_by(IslemDB.tur)
        ).all()
        toplam_tur = {tur: int(toplam) for tur, toplam in birincil}
        odenen = (
            self.db.scalar(
                select(func.coalesce(func.sum(IslemDB.tutar_kurus), 0)).where(
                    IslemDB.kullanici_id == self.kullanici_id,
                    IslemDB.tur == "kredi_odemesi",
                    IslemDB.karsi_hesap_id == kredi_hesap.id,
                )
            )
            or 0
        )

        acilis = (
            yeni_acilis_kurus
            if yeni_acilis_kurus is not None
            else kredi_hesap.acilis_kurus
        )
        yeni_toplam_borclanma = (
            acilis
            + toplam_tur.get("gider", 0)
            + toplam_tur.get("kredi_faizi", 0)
            + gider_fark_kurus
        )
        if yeni_toplam_borclanma < int(odenen):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bu değişiklik kredi kartına yapılmış ödemelerle çelişeceği için engellendi",
            )

        acik_ekstreler = (
            self.db.execute(
                select(KrediEkstresiDB).where(
                    KrediEkstresiDB.kullanici_id == self.kullanici_id,
                    KrediEkstresiDB.kredi_hesap_id == kredi_hesap.id,
                    KrediEkstresiDB.faiz_uygulandi_mi.is_(False),
                )
            )
            .scalars()
            .all()
        )
        yeni_kalan_borc = yeni_toplam_borclanma - int(odenen)
        for ekstre in acik_ekstreler:
            kalan_ekstre = max(0, ekstre.ekstre_borcu_kurus - ekstre.odenen_kurus)
            if yeni_kalan_borc < kalan_ekstre:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Bu değişiklik mevcut açık ekstrenin kalan borcunu bozacağı için engellendi",
                )

    def guncelle(self, hesap_id: int, veri: HesapGuncelleGirdi) -> HesapCikti:
        hesap = self._hesap_getir(hesap_id)
        if hesap.arsivlendi_mi:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Arşivlenmiş hesap düzenlenemez, önce geri yükleyin",
            )
        if hesap.tur == "kredi" and veri.acilis_kurus != hesap.acilis_kurus:
            devretmis_ekstre = self.db.scalar(
                select(KrediEkstresiDB.id)
                .where(
                    KrediEkstresiDB.kullanici_id == self.kullanici_id,
                    KrediEkstresiDB.kredi_hesap_id == hesap.id,
                    KrediEkstresiDB.faiz_uygulandi_mi.is_(True),
                )
                .limit(1)
            )
            if devretmis_ekstre is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Faiz uygulanarak devretmiş ekstresi bulunan kredi kartının açılış borcu değiştirilemez",
                )
            self.kredi_borclanma_alt_siniri_dogrula(
                hesap, yeni_acilis_kurus=veri.acilis_kurus
            )
        eski_ad = hesap.ad
        hesap.ad = veri.ad
        hesap.acilis_kurus = veri.acilis_kurus
        hesap.kredi_limiti_kurus = (
            veri.kredi_limiti_kurus if hesap.tur == "kredi" else None
        )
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
        bakiyeler = self._bakiye_haritasi_hesapla([hesap])
        return self._hesap_ciktisina_cevir(hesap, *bakiyeler[hesap.id])

    def arsivle(
        self, hesap_id: int, simdi: datetime | None = None
    ) -> HesapCikti:
        hesap = self._hesap_getir(hesap_id)
        if hesap.arsivlendi_mi:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bu hesap zaten arşivlenmiş",
            )
        arsiv_zamani, silme_zamani = arsiv_zamanlari_hesapla(simdi)
        hesap.arsivlendi_mi = True
        hesap.arsivlenme_zamani = arsiv_zamani
        hesap.kalici_silme_zamani = silme_zamani
        self.db.commit()
        self.db.refresh(hesap)
        bakiyeler = self._bakiye_haritasi_hesapla([hesap])
        return self._hesap_ciktisina_cevir(hesap, *bakiyeler[hesap.id])

    def toplu_arsivle(
        self, veri: TopluArsivleGirdi, simdi: datetime | None = None
    ) -> TopluArsivleCikti:
        """Kullanıcının tüm veya belirli türdeki aktif hesaplarını 30 gün arşive alır."""
        stmt = select(HesapDB).where(
            HesapDB.kullanici_id == self.kullanici_id,
            HesapDB.arsivlendi_mi.is_(False),
        )
        if veri.tur is not None:
            stmt = stmt.where(HesapDB.tur == veri.tur)

        hesaplar = self.db.execute(stmt).scalars().all()
        if not hesaplar:
            return TopluArsivleCikti(
                arsivlenen_adet=0,
                kalici_silme_zamani=None,
                mesaj="Arşivlenecek aktif hesap bulunamadı",
            )

        arsiv_zamani, silme_zamani = arsiv_zamanlari_hesapla(simdi)
        for hesap in hesaplar:
            hesap.arsivlendi_mi = True
            hesap.arsivlenme_zamani = arsiv_zamani
            hesap.kalici_silme_zamani = silme_zamani
        self.db.commit()

        return TopluArsivleCikti(
            arsivlenen_adet=len(hesaplar),
            kalici_silme_zamani=silme_zamani,
            mesaj=f"{len(hesaplar)} hesap 30 günlük arşive taşındı",
        )

    def geri_yukle(
        self, hesap_id: int, simdi: datetime | None = None
    ) -> HesapCikti:
        suresi_dolan_arsivleri_temizle(self.db, self.kullanici_id, simdi=simdi)
        hesap = self._hesap_getir(hesap_id)
        if not hesap.arsivlendi_mi:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bu hesap zaten aktif durumda",
            )
        hesap.arsivlendi_mi = False
        hesap.arsivlenme_zamani = None
        hesap.kalici_silme_zamani = None
        self.db.commit()
        self.db.refresh(hesap)
        bakiyeler = self._bakiye_haritasi_hesapla([hesap])
        return self._hesap_ciktisina_cevir(hesap, *bakiyeler[hesap.id])

    def gecmis_islemleri_listele(
        self, hesap_id: int, simdi: datetime | None = None
    ) -> list[HesapIslemGecmisiCikti]:
        """Aktif veya arşivdeki hesabın geçmiş işlem kayıtlarını salt-okunur döner."""
        suresi_dolan_arsivleri_temizle(self.db, self.kullanici_id, simdi=simdi)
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
            kategori_adi, silindi_mi, _ = kategori_etiketi_coz(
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
