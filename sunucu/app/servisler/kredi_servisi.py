"""Kredi kartı ekstresi, nakit/banka ödemesi ve tek seferlik dönem faiz devri servisi."""

from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.modeller import (
    KrediEkstreCikti,
    KrediEkstreDetayCikti,
    KrediEkstreGuncelleGirdi,
    KrediEkstreOlusturGirdi,
    KrediFaizDevirCikti,
    KrediOdemeCikti,
    KrediOdemeGirdi,
)
from app.orm_modeller import HesapDB, IslemDB, KrediEkstresiDB
from app.servisler.arsiv_servisi import suresi_dolan_arsivleri_temizle
from app.servisler.hesap_servisi import HesapServisi
from app.servisler.islem_servisi import IslemServisi


def _simdi_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sonraki_donem_ilk_gunu(donem: str) -> str:
    """Devir faizinin bir sonraki ayın gider raporunda görünmesi için ilk günü üretir."""
    yil = int(donem[:4])
    ay = int(donem[5:])
    if ay == 12:
        return f"{yil + 1:04d}-01-01"
    return f"{yil:04d}-{ay + 1:02d}-01"


def _faiz_kurus_hesapla(kalan_kurus: int, oran_bp: int) -> int:
    """Kalan borca baz puan (bp) faiz oranını uygular ve en yakın kuruşa yuvarlar."""
    if kalan_kurus <= 0 or oran_bp <= 0:
        return 0
    ham = (Decimal(kalan_kurus) * Decimal(oran_bp)) / Decimal(10_000)
    return int(ham.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


class KrediServisi:
    """Kullanıcıya özel kredi kartı ekstrelerini, ödemeleri ve faiz devirlerini yönetir."""

    def __init__(self, db: Session, kullanici_id: int) -> None:
        self.db = db
        self.kullanici_id = kullanici_id

    def _kredi_hesabi_dogrula(
        self, kredi_hesap_id: int, *, aktif_zorunlu: bool
    ) -> HesapDB:
        hesap = HesapServisi(self.db, self.kullanici_id)._hesap_getir(kredi_hesap_id)
        if hesap.tur != "kredi":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Seçilen hesap bir kredi kartı hesabı değildir",
            )
        if aktif_zorunlu and hesap.arsivlendi_mi:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Arşivlenmiş kredi kartı hesabında yeni ekstre veya ödeme yapılamaz",
            )
        return hesap

    def _odeme_hesabi_dogrula(self, odeme_hesap_id: int) -> HesapDB:
        hesap = HesapServisi(self.db, self.kullanici_id).aktif_hesap_dogrula(
            odeme_hesap_id
        )
        if hesap.tur not in ("nakit", "banka"):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Ödeme kaynağı olarak yalnızca nakit veya banka hesabı seçilebilir",
            )
        return hesap

    def _ekstre_getir(self, ekstre_id: int) -> KrediEkstresiDB:
        ekstre = self.db.execute(
            select(KrediEkstresiDB)
            .options(joinedload(KrediEkstresiDB.kredi_hesap))
            .where(KrediEkstresiDB.id == ekstre_id)
        ).scalar_one_or_none()
        if ekstre is None or ekstre.kullanici_id != self.kullanici_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Kredi ekstresi bulunamadı",
            )
        return ekstre

    def _ekstre_ciktisina_cevir(
        self,
        ekstre: KrediEkstresiDB,
        kredi_hesap: HesapDB,
        guncel_kart_borcu_kurus: int,
    ) -> KrediEkstreCikti:
        kalan_ekstre = max(0, ekstre.ekstre_borcu_kurus - ekstre.odenen_kurus)
        kalan_asgari = min(
            kalan_ekstre, max(0, ekstre.asgari_odeme_kurus - ekstre.odenen_kurus)
        )
        if (
            kredi_hesap.kredi_limiti_kurus is not None
            and kredi_hesap.kredi_limiti_kurus > 0
        ):
            kullanim_yuzdesi: int | None = (
                guncel_kart_borcu_kurus * 100
            ) // kredi_hesap.kredi_limiti_kurus
        else:
            kullanim_yuzdesi = None

        return KrediEkstreCikti(
            id=ekstre.id,
            kredi_hesap_id=ekstre.kredi_hesap_id,
            kredi_hesap_adi=kredi_hesap.ad,
            donem=ekstre.donem,
            ekstre_borcu_kurus=ekstre.ekstre_borcu_kurus,
            asgari_odeme_kurus=ekstre.asgari_odeme_kurus,
            son_odeme_tarihi=ekstre.son_odeme_tarihi,
            aylik_faiz_orani_bp=ekstre.aylik_faiz_orani_bp,
            odenen_kurus=ekstre.odenen_kurus,
            kalan_ekstre_borcu_kurus=kalan_ekstre,
            kalan_asgari_odeme_kurus=kalan_asgari,
            devreden_borc_kurus=ekstre.devreden_borc_kurus,
            uygulanan_faiz_kurus=ekstre.uygulanan_faiz_kurus,
            faiz_uygulandi_mi=ekstre.faiz_uygulandi_mi,
            guncel_kart_borcu_kurus=guncel_kart_borcu_kurus,
            kredi_limiti_kurus=kredi_hesap.kredi_limiti_kurus,
            kredi_kullanim_yuzdesi=kullanim_yuzdesi,
            asgari_tamamlandi_mi=ekstre.odenen_kurus >= ekstre.asgari_odeme_kurus,
            tamamen_odendi_mi=kalan_ekstre == 0,
            asgari_alti_uyari=(
                ekstre.odenen_kurus > 0
                and ekstre.odenen_kurus < ekstre.asgari_odeme_kurus
            ),
            olusturma_zamani=ekstre.olusturma_zamani,
        )

    def _onceki_en_son_ekstre(
        self, kredi_hesap_id: int, donem: str
    ) -> KrediEkstresiDB | None:
        return self.db.execute(
            select(KrediEkstresiDB)
            .where(
                KrediEkstresiDB.kullanici_id == self.kullanici_id,
                KrediEkstresiDB.kredi_hesap_id == kredi_hesap_id,
                KrediEkstresiDB.donem < donem,
            )
            .order_by(KrediEkstresiDB.donem.desc())
            .limit(1)
        ).scalar_one_or_none()

    def _kart_guncel_borcu(self, kredi_hesap: HesapDB) -> int:
        bakiyeler = HesapServisi(
            self.db, self.kullanici_id
        )._bakiye_haritasi_hesapla([kredi_hesap])
        return bakiyeler[kredi_hesap.id][1]

    def _doneme_devir_faizi_uygula(
        self, ekstre: KrediEkstresiDB, kredi_hesap: HesapDB | None = None
    ) -> IslemDB | None:
        """Kapanmamış ekstreye yalnızca kendi aylık faiz oranıyla tek kez devir faizi uygular."""
        if ekstre.faiz_uygulandi_mi:
            return None

        hesap = kredi_hesap or ekstre.kredi_hesap
        guncel_kart_borcu = self._kart_guncel_borcu(hesap)
        kalan_ekstre = max(0, ekstre.ekstre_borcu_kurus - ekstre.odenen_kurus)
        # Borcu silinen veya sıfırlanan kartta kalan ekstre borcu güncel borçla sınırlandırılır.
        faiz_matrahi = min(kalan_ekstre, guncel_kart_borcu)

        # Karar 2: Yalnızca önceki ekstrenin kendi faiz oranı kullanılır (%0 ise 0).
        faiz_kurus = _faiz_kurus_hesapla(faiz_matrahi, ekstre.aylik_faiz_orani_bp)
        faiz_islem: IslemDB | None = None

        if faiz_kurus > 0:
            faiz_islem = IslemDB(
                kullanici_id=self.kullanici_id,
                hesap_id=ekstre.kredi_hesap_id,
                hesap_adi_anlik=hesap.ad,
                karsi_hesap_id=None,
                kategori_id=None,
                kategori_adi_anlik=None,
                kredi_ekstre_id=ekstre.id,
                tur="kredi_faizi",
                kaynak="kredi_faiz",
                tutar_kurus=faiz_kurus,
                # Karar 1: Devir faizi sonraki dönemin ilk günü tarihli kaydedilir.
                tarih=_sonraki_donem_ilk_gunu(ekstre.donem),
                aciklama=f"{ekstre.donem} dönemi devir faizi",
                eksi_bakiye_uyari=False,
                asgari_alti_uyari=False,
                olusturma_zamani=_simdi_iso(),
            )
            self.db.add(faiz_islem)

        ekstre.uygulanan_faiz_kurus = faiz_kurus
        ekstre.devreden_borc_kurus = faiz_matrahi + faiz_kurus
        ekstre.faiz_uygulandi_mi = True
        return faiz_islem

    def listele(
        self,
        kredi_hesap_id: int | None = None,
        simdi: datetime | None = None,
    ) -> list[KrediEkstreCikti]:
        suresi_dolan_arsivleri_temizle(self.db, self.kullanici_id, simdi=simdi)

        stmt = (
            select(KrediEkstresiDB)
            .options(joinedload(KrediEkstresiDB.kredi_hesap))
            .where(KrediEkstresiDB.kullanici_id == self.kullanici_id)
        )
        if kredi_hesap_id is not None:
            self._kredi_hesabi_dogrula(kredi_hesap_id, aktif_zorunlu=False)
            stmt = stmt.where(KrediEkstresiDB.kredi_hesap_id == kredi_hesap_id)

        ekstreler = (
            self.db.execute(
                stmt.order_by(
                    KrediEkstresiDB.donem.desc(), KrediEkstresiDB.id.desc()
                )
            )
            .scalars()
            .all()
        )
        if not ekstreler:
            return []

        hesaplar = list({e.kredi_hesap_id: e.kredi_hesap for e in ekstreler}.values())
        bakiyeler = HesapServisi(
            self.db, self.kullanici_id
        )._bakiye_haritasi_hesapla(hesaplar)
        return [
            self._ekstre_ciktisina_cevir(
                e, e.kredi_hesap, bakiyeler[e.kredi_hesap_id][1]
            )
            for e in ekstreler
        ]

    def detay_getir(
        self, ekstre_id: int, simdi: datetime | None = None
    ) -> KrediEkstreDetayCikti:
        suresi_dolan_arsivleri_temizle(self.db, self.kullanici_id, simdi=simdi)
        ekstre = self._ekstre_getir(ekstre_id)
        bakiyeler = HesapServisi(
            self.db, self.kullanici_id
        )._bakiye_haritasi_hesapla([ekstre.kredi_hesap])

        hareketler = (
            self.db.execute(
                select(IslemDB)
                .options(joinedload(IslemDB.hesap), joinedload(IslemDB.kategori))
                .where(
                    IslemDB.kullanici_id == self.kullanici_id,
                    IslemDB.kredi_ekstre_id == ekstre.id,
                )
                .order_by(IslemDB.tarih.desc(), IslemDB.id.desc())
            )
            .scalars()
            .all()
        )
        islem_servisi = IslemServisi(self.db, self.kullanici_id)
        return KrediEkstreDetayCikti(
            ekstre=self._ekstre_ciktisina_cevir(
                ekstre, ekstre.kredi_hesap, bakiyeler[ekstre.kredi_hesap_id][1]
            ),
            hareketler=[islem_servisi._ciktisina_cevir(h) for h in hareketler],
        )

    def olustur(self, veri: KrediEkstreOlusturGirdi) -> KrediEkstreCikti:
        kredi_hesap = self._kredi_hesabi_dogrula(
            veri.kredi_hesap_id, aktif_zorunlu=True
        )

        mevcut = self.db.execute(
            select(KrediEkstresiDB).where(
                KrediEkstresiDB.kredi_hesap_id == veri.kredi_hesap_id,
                KrediEkstresiDB.donem == veri.donem,
            )
        ).scalar_one_or_none()
        if mevcut is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bu kredi kartı ve dönem için ekstre zaten girilmiş",
            )

        # Daha yeni dönem varken geçmiş döneme ekstre eklenmesi aynı borcun
        # birden fazla kez faizlendirilmesine yol açacağı için engellenir.
        daha_yeni_var = self.db.scalar(
            select(KrediEkstresiDB.id)
            .where(
                KrediEkstresiDB.kullanici_id == self.kullanici_id,
                KrediEkstresiDB.kredi_hesap_id == kredi_hesap.id,
                KrediEkstresiDB.donem > veri.donem,
            )
            .limit(1)
        )
        if daha_yeni_var is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Daha yeni bir dönem ekstresi bulunduğu için geçmiş döneme yeni ekstre eklenemez",
            )

        # Yeni dönem açıldığında kapatılmamış önceki ekstreler kendi faiz oranlarıyla devreder.
        onceki_ekstreler = (
            self.db.execute(
                select(KrediEkstresiDB)
                .where(
                    KrediEkstresiDB.kullanici_id == self.kullanici_id,
                    KrediEkstresiDB.kredi_hesap_id == kredi_hesap.id,
                    KrediEkstresiDB.donem < veri.donem,
                    KrediEkstresiDB.faiz_uygulandi_mi.is_(False),
                )
                .order_by(KrediEkstresiDB.donem.asc())
            )
            .scalars()
            .all()
        )
        for onceki in onceki_ekstreler:
            self._doneme_devir_faizi_uygula(onceki, kredi_hesap=kredi_hesap)
            self.db.flush()

        guncel_kart_borcu = self._kart_guncel_borcu(kredi_hesap)
        if guncel_kart_borcu == 0 and veri.ekstre_borcu_kurus > 0:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Güncel borcu bulunmayan kredi kartına pozitif ekstre borcu girilemez",
            )
        if veri.ekstre_borcu_kurus > guncel_kart_borcu:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Ekstre borcu, kredi kartının güncel toplam borcunu (devreden borç ve dönem içi harcamalar dahil) aşamaz",
            )

        en_son_onceki = self._onceki_en_son_ekstre(kredi_hesap.id, veri.donem)
        alt_sinir = (
            min(en_son_onceki.devreden_borc_kurus, guncel_kart_borcu)
            if en_son_onceki is not None
            else 0
        )
        if veri.ekstre_borcu_kurus < alt_sinir:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Ekstre borcu, önceki dönemden devreden borç tutarından az olamaz",
            )

        ekstre = KrediEkstresiDB(
            kullanici_id=self.kullanici_id,
            kredi_hesap_id=kredi_hesap.id,
            donem=veri.donem,
            ekstre_borcu_kurus=veri.ekstre_borcu_kurus,
            asgari_odeme_kurus=veri.asgari_odeme_kurus,
            son_odeme_tarihi=veri.son_odeme_tarihi,
            aylik_faiz_orani_bp=veri.aylik_faiz_orani_bp,
            olusturma_zamani=_simdi_iso(),
        )
        self.db.add(ekstre)
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bu dönem için ekstre veya faiz kaydı çakıştı",
            ) from None

        self.db.refresh(ekstre)
        bakiyeler = HesapServisi(
            self.db, self.kullanici_id
        )._bakiye_haritasi_hesapla([kredi_hesap])
        return self._ekstre_ciktisina_cevir(
            ekstre, kredi_hesap, bakiyeler[kredi_hesap.id][1]
        )

    def guncelle(
        self, ekstre_id: int, veri: KrediEkstreGuncelleGirdi
    ) -> KrediEkstreCikti:
        ekstre = self._ekstre_getir(ekstre_id)
        kredi_hesap = self._kredi_hesabi_dogrula(
            ekstre.kredi_hesap_id, aktif_zorunlu=True
        )

        # Karar 4: Faiz uygulanarak devretmiş ekstrede finansal tutar/oran kilitlenir;
        # yalnızca son ödeme tarihi not amaçlı güncellenebilir.
        if ekstre.faiz_uygulandi_mi:
            finansal_degisiklik = (
                veri.ekstre_borcu_kurus != ekstre.ekstre_borcu_kurus
                or veri.asgari_odeme_kurus != ekstre.asgari_odeme_kurus
                or veri.aylik_faiz_orani_bp != ekstre.aylik_faiz_orani_bp
            )
            if finansal_degisiklik:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Faiz uygulanarak devretmiş ekstrenin borç, asgari ödeme veya faiz oranı sonradan değiştirilemez; yalnızca son ödeme tarihi düzenlenebilir",
                )
            ekstre.son_odeme_tarihi = veri.son_odeme_tarihi
        else:
            if veri.ekstre_borcu_kurus < ekstre.odenen_kurus:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Ekstre borcu, bu ekstre için yapılmış toplam ödemeden az olamaz",
                )
            guncel_kart_borcu = self._kart_guncel_borcu(kredi_hesap)
            azami_ekstre = guncel_kart_borcu + ekstre.odenen_kurus
            if veri.ekstre_borcu_kurus > azami_ekstre:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Ekstre borcu, kredi kartının güncel borcu ve yapılmış ödemeler toplamını aşamaz",
                )
            en_son_onceki = self._onceki_en_son_ekstre(kredi_hesap.id, ekstre.donem)
            alt_sinir = (
                min(en_son_onceki.devreden_borc_kurus, azami_ekstre)
                if en_son_onceki is not None
                else 0
            )
            if veri.ekstre_borcu_kurus < alt_sinir:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Ekstre borcu, önceki dönemden devreden borç tutarından az olamaz",
                )
            ekstre.ekstre_borcu_kurus = veri.ekstre_borcu_kurus
            ekstre.asgari_odeme_kurus = veri.asgari_odeme_kurus
            ekstre.son_odeme_tarihi = veri.son_odeme_tarihi
            ekstre.aylik_faiz_orani_bp = veri.aylik_faiz_orani_bp

        self.db.commit()
        self.db.refresh(ekstre)
        bakiyeler = HesapServisi(
            self.db, self.kullanici_id
        )._bakiye_haritasi_hesapla([kredi_hesap])
        return self._ekstre_ciktisina_cevir(
            ekstre, kredi_hesap, bakiyeler[kredi_hesap.id][1]
        )

    def faiz_uygula(self, ekstre_id: int) -> KrediFaizDevirCikti:
        ekstre = self._ekstre_getir(ekstre_id)
        kredi_hesap = self._kredi_hesabi_dogrula(
            ekstre.kredi_hesap_id, aktif_zorunlu=True
        )
        if ekstre.faiz_uygulandi_mi:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bu dönem için faiz devri zaten uygulandı; aynı döneme ikinci kez faiz uygulanamaz",
            )

        faiz_islem = self._doneme_devir_faizi_uygula(ekstre, kredi_hesap=kredi_hesap)
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bu dönem için faiz kaydı zaten mevcut",
            ) from None

        self.db.refresh(ekstre)
        faiz_cikti = None
        if faiz_islem is not None:
            islem_servisi = IslemServisi(self.db, self.kullanici_id)
            faiz_cikti = islem_servisi._ciktisina_cevir(
                islem_servisi._islem_getir(faiz_islem.id)
            )

        bakiyeler = HesapServisi(
            self.db, self.kullanici_id
        )._bakiye_haritasi_hesapla([kredi_hesap])
        ekstre_cikti = self._ekstre_ciktisina_cevir(
            ekstre, kredi_hesap, bakiyeler[kredi_hesap.id][1]
        )

        if ekstre.uygulanan_faiz_kurus == 0:
            mesaj = (
                f"{ekstre.donem} dönemi faizsiz olarak devredildi "
                f"(kalan devreden borç: {ekstre.devreden_borc_kurus} kuruş)."
            )
        else:
            mesaj = (
                f"{ekstre.donem} dönemi için devir faizi uygulandı; "
                f"sonraki ay raporuna 'Kredi Faizi' olarak yansıtıldı."
            )

        return KrediFaizDevirCikti(
            ekstre=ekstre_cikti,
            faiz_islemi=faiz_cikti,
            uygulanan_faiz_kurus=ekstre.uygulanan_faiz_kurus,
            devreden_borc_kurus=ekstre.devreden_borc_kurus,
            mesaj=mesaj,
        )

    def odeme_yap(self, ekstre_id: int, veri: KrediOdemeGirdi) -> KrediOdemeCikti:
        """Ödeme, bakiye denetimi ve ekstre güncellemesini tek transaction'da yürütür."""
        ekstre = self._ekstre_getir(ekstre_id)
        kredi_hesap = self._kredi_hesabi_dogrula(
            ekstre.kredi_hesap_id, aktif_zorunlu=True
        )
        odeme_hesap = self._odeme_hesabi_dogrula(veri.odeme_hesap_id)

        # Karar 5: Devretmiş (faiz uygulanmış) eski ekstreye doğrudan ödeme kapatılır.
        if ekstre.faiz_uygulandi_mi:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bu dönem devrettiği için eski ekstreye yeni ödeme yapılamaz; ödemeyi güncel dönem ekstresi üzerinden yapın",
            )

        kalan_ekstre = max(0, ekstre.ekstre_borcu_kurus - ekstre.odenen_kurus)
        bakiyeler = HesapServisi(
            self.db, self.kullanici_id
        )._bakiye_haritasi_hesapla([kredi_hesap, odeme_hesap])
        guncel_kart_borcu = bakiyeler[kredi_hesap.id][1]
        odeme_hesap_bakiye = bakiyeler[odeme_hesap.id][0]

        if veri.odeme_tipi == "tam":
            if kalan_ekstre == 0:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Bu ekstrenin kalan borcu bulunmuyor",
                )
            if guncel_kart_borcu == 0:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Kredi kartının güncel borcu bulunmuyor",
                )
            odenecek_kurus = min(kalan_ekstre, guncel_kart_borcu)
        elif veri.odeme_tipi == "asgari":
            kalan_asgari = min(
                kalan_ekstre, max(0, ekstre.asgari_odeme_kurus - ekstre.odenen_kurus)
            )
            if kalan_asgari == 0:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Bu ekstrenin asgari ödeme tutarı zaten karşılanmış",
                )
            if guncel_kart_borcu == 0:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Kredi kartının güncel borcu bulunmuyor",
                )
            odenecek_kurus = min(kalan_asgari, guncel_kart_borcu)
        else:
            assert veri.tutar_kurus is not None
            # Karar 3: Özel ödeme kalan ekstre borcunu da güncel kart borcunu da aşamaz.
            if veri.tutar_kurus > kalan_ekstre:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Özel ödeme tutarı kalan ekstre borcunu aşamaz",
                )
            if veri.tutar_kurus > guncel_kart_borcu:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Özel ödeme tutarı güncel kredi kartı borcunu aşamaz",
                )
            odenecek_kurus = veri.tutar_kurus

        if odeme_hesap_bakiye < odenecek_kurus:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Seçilen '{odeme_hesap.ad}' hesabında yeterli bakiye yok; "
                    "ödeme kaydedilmedi ve kredi kartı borcunuz devam ediyor"
                ),
            )

        yeni_toplam_odenen = ekstre.odenen_kurus + odenecek_kurus
        asgari_alti = yeni_toplam_odenen < ekstre.asgari_odeme_kurus
        uyari_mesaji = (
            f"Yapılan ödeme sonrasında {ekstre.donem} dönemi toplam ödemesi "
            "asgari ödeme tutarının altında kaldı; kalan borç faizle devredebilir."
            if asgari_alti
            else None
        )

        islem = IslemDB(
            kullanici_id=self.kullanici_id,
            hesap_id=odeme_hesap.id,
            hesap_adi_anlik=odeme_hesap.ad,
            karsi_hesap_id=kredi_hesap.id,
            kategori_id=None,
            kategori_adi_anlik=None,
            kredi_ekstre_id=ekstre.id,
            tur="kredi_odemesi",
            kaynak="kredi_odeme",
            tutar_kurus=odenecek_kurus,
            tarih=veri.tarih,
            aciklama=veri.aciklama or f"{ekstre.donem} dönemi kredi kartı ödemesi",
            asgari_alti_uyari=asgari_alti,
            eksi_bakiye_uyari=False,
            olusturma_zamani=_simdi_iso(),
        )
        self.db.add(islem)
        ekstre.odenen_kurus = yeni_toplam_odenen
        self.db.commit()

        self.db.refresh(ekstre)
        self.db.refresh(islem)

        guncel_bakiyeler = HesapServisi(
            self.db, self.kullanici_id
        )._bakiye_haritasi_hesapla([kredi_hesap, odeme_hesap])
        yeni_kart_borcu = guncel_bakiyeler[kredi_hesap.id][1]
        yeni_odeme_hesap_bakiye = guncel_bakiyeler[odeme_hesap.id][0]

        islem_servisi = IslemServisi(self.db, self.kullanici_id)
        return KrediOdemeCikti(
            ekstre=self._ekstre_ciktisina_cevir(
                ekstre, kredi_hesap, yeni_kart_borcu
            ),
            islem=islem_servisi._ciktisina_cevir(islem_servisi._islem_getir(islem.id)),
            odenen_tutar_kurus=odenecek_kurus,
            asgari_alti_uyari=asgari_alti,
            uyari_mesaji=uyari_mesaji,
            odeme_hesap_guncel_bakiye_kurus=yeni_odeme_hesap_bakiye,
            kredi_kart_guncel_borc_kurus=yeni_kart_borcu,
        )
