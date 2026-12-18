"""Gider kategorilerine odaklı aylık bütçe yönetimi (E3 bileşik UniqueConstraint ile)."""

from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.modeller import (
    ButceCikti,
    ButceGuncelleGirdi,
    ButceOlusturGirdi,
    ay_bicimini_dogrula,
)
from app.orm_modeller import ButceDB, IslemDB, KategoriDB
from app.servisler.arsiv_servisi import suresi_dolan_arsivleri_temizle
from app.servisler.kategori_servisi import KategoriServisi


class ButceServisi:
    """Kullanıcıya özel aylık gider bütçelerini yönetir."""

    def __init__(self, db: Session, kullanici_id: int) -> None:
        self.db = db
        self.kullanici_id = kullanici_id

    def _butce_getir(self, butce_id: int) -> ButceDB:
        butce = self.db.execute(
            select(ButceDB)
            .options(joinedload(ButceDB.kategori))
            .where(ButceDB.id == butce_id)
        ).scalar_one_or_none()
        if butce is None or butce.kullanici_id != self.kullanici_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Bütçe bulunamadı",
            )
        return butce

    def _harcanan_haritasi(self, ay: str) -> dict[int, int]:
        satirlar = self.db.execute(
            select(
                IslemDB.kategori_id,
                func.coalesce(func.sum(IslemDB.tutar_kurus), 0),
            )
            .where(
                IslemDB.kullanici_id == self.kullanici_id,
                IslemDB.kategori_id.is_not(None),
                IslemDB.tur.in_(["gider", "kredi_faizi"]),
                IslemDB.tarih >= f"{ay}-01",
                IslemDB.tarih <= f"{ay}-31",
            )
            .group_by(IslemDB.kategori_id)
        ).all()
        return {
            int(kat_id): int(toplam)
            for kat_id, toplam in satirlar
            if kat_id is not None
        }

    def _ciktisina_cevir(
        self, butce: ButceDB, kategori: KategoriDB, harcanan_kurus: int
    ) -> ButceCikti:
        kalan = butce.sinir_kurus - harcanan_kurus
        yuzde = (harcanan_kurus * 100) // butce.sinir_kurus
        return ButceCikti(
            id=butce.id,
            kategori_id=butce.kategori_id,
            kategori_adi=kategori.ad,
            kategori_arsivli_mi=kategori.arsivlendi_mi,
            ay=butce.ay,
            sinir_kurus=butce.sinir_kurus,
            harcanan_kurus=harcanan_kurus,
            kalan_kurus=kalan,
            yuzde=yuzde,
            olusturma_zamani=butce.olusturma_zamani,
        )

    def listele(
        self, ay: str, simdi: datetime | None = None
    ) -> list[ButceCikti]:
        try:
            gecerli_ay = ay_bicimini_dogrula(ay)
        except ValueError as err:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(err),
            ) from None

        suresi_dolan_arsivleri_temizle(self.db, self.kullanici_id, simdi=simdi)

        butceler = (
            self.db.execute(
                select(ButceDB)
                .options(joinedload(ButceDB.kategori))
                .where(
                    ButceDB.kullanici_id == self.kullanici_id,
                    ButceDB.ay == gecerli_ay,
                )
                .order_by(ButceDB.id)
            )
            .scalars()
            .all()
        )
        harcananlar = self._harcanan_haritasi(gecerli_ay)
        return [
            self._ciktisina_cevir(
                b, b.kategori, harcananlar.get(b.kategori_id, 0)
            )
            for b in butceler
        ]

    def olustur(self, veri: ButceOlusturGirdi) -> ButceCikti:
        kategori = KategoriServisi(
            self.db, self.kullanici_id
        ).aktif_kategori_dogrula(veri.kategori_id)
        if kategori.tur != "gider":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Aylık bütçe yalnızca gider kategorileri için oluşturulabilir",
            )

        mevcut = self.db.execute(
            select(ButceDB).where(
                ButceDB.kullanici_id == self.kullanici_id,
                ButceDB.kategori_id == veri.kategori_id,
                ButceDB.ay == veri.ay,
            )
        ).scalar_one_or_none()
        if mevcut is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bu kategori ve ay için bütçe zaten tanımlı",
            )

        from datetime import timezone

        butce = ButceDB(
            kullanici_id=self.kullanici_id,
            kategori_id=veri.kategori_id,
            ay=veri.ay,
            sinir_kurus=veri.sinir_kurus,
            olusturma_zamani=datetime.now(timezone.utc).isoformat(),
        )
        self.db.add(butce)
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Bu kategori ve ay için bütçe zaten tanımlı",
            ) from None
        self.db.refresh(butce)
        harcanan = self._harcanan_haritasi(butce.ay).get(butce.kategori_id, 0)
        return self._ciktisina_cevir(butce, kategori, harcanan)

    def guncelle(self, butce_id: int, veri: ButceGuncelleGirdi) -> ButceCikti:
        butce = self._butce_getir(butce_id)
        if butce.kategori.arsivlendi_mi:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Arşivlenmiş kategoriye bağlı bütçe güncellenemez",
            )
        butce.sinir_kurus = veri.sinir_kurus
        self.db.commit()
        self.db.refresh(butce)
        harcanan = self._harcanan_haritasi(butce.ay).get(butce.kategori_id, 0)
        return self._ciktisina_cevir(butce, butce.kategori, harcanan)

    def sil(self, butce_id: int) -> None:
        butce = self._butce_getir(butce_id)
        if butce.kategori.arsivlendi_mi:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Arşivlenmiş kategoriye bağlı bütçe silinemez",
            )
        self.db.delete(butce)
        self.db.commit()
