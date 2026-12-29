"""Gelir ve gider işlemleri CRUD, süzgeçleme, sayfalama ve kategori anlık görüntüsü."""

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.modeller import (
    IslemCikti,
    IslemGuncelleGirdi,
    IslemOlusturGirdi,
    IslemTuru,
    tarih_bicimini_dogrula,
)
from app.orm_modeller import IslemDB
from app.servisler.hesap_servisi import HesapServisi
from app.servisler.kategori_servisi import KategoriServisi
from app.servisler.rapor_servisi import hesap_etiketi_coz, kategori_etiketi_coz


class IslemServisi:
    """Kullanıcıya özel işlem kayıtlarını sahiplik kurallarıyla yönetir."""

    def __init__(self, db: Session, kullanici_id: int) -> None:
        self.db = db
        self.kullanici_id = kullanici_id

    def _islem_getir(self, islem_id: int) -> IslemDB:
        islem = self.db.execute(
            select(IslemDB)
            .options(joinedload(IslemDB.hesap), joinedload(IslemDB.kategori))
            .where(IslemDB.id == islem_id)
        ).scalar_one_or_none()
        if islem is None or islem.kullanici_id != self.kullanici_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="İşlem bulunamadı",
            )
        return islem

    def _ciktisina_cevir(self, islem: IslemDB) -> IslemCikti:
        kategori_adi, silindi_mi = kategori_etiketi_coz(
            islem.kategori_id,
            islem.kategori,
            islem.kategori_adi_anlik,
            islem_turu=islem.tur,
        )
        return IslemCikti(
            id=islem.id,
            hesap_id=islem.hesap_id,
            hesap_adi=hesap_etiketi_coz(
                islem.hesap_id, islem.hesap, islem.hesap_adi_anlik
            ),
            karsi_hesap_id=islem.karsi_hesap_id,
            kategori_id=islem.kategori_id,
            kategori_adi=kategori_adi,
            kategori_silindi_mi=silindi_mi,
            tur=islem.tur,  # type: ignore[arg-type]
            kaynak=islem.kaynak,  # type: ignore[arg-type]
            tutar_kurus=islem.tutar_kurus,
            tarih=islem.tarih,
            aciklama=islem.aciklama,
            olusturma_zamani=islem.olusturma_zamani,
        )

    def listele(
        self,
        *,
        baslangic: str | None = None,
        bitis: str | None = None,
        hesap_id: int | None = None,
        kategori_id: int | None = None,
        tur: IslemTuru | None = None,
        sayfa: int = 1,
        boyut: int = 20,
    ) -> tuple[list[IslemCikti], int]:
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

        toplam = (
            self.db.scalar(
                select(func.count()).select_from(IslemDB).where(*kosullar)
            )
            or 0
        )

        satirlar = (
            self.db.execute(
                select(IslemDB)
                .options(joinedload(IslemDB.hesap), joinedload(IslemDB.kategori))
                .where(*kosullar)
                .order_by(IslemDB.tarih.desc(), IslemDB.id.desc())
                .limit(boyut)
                .offset((sayfa - 1) * boyut)
            )
            .scalars()
            .all()
        )
        return [self._ciktisina_cevir(s) for s in satirlar], int(toplam)

    def detay_getir(self, islem_id: int) -> IslemCikti:
        return self._ciktisina_cevir(self._islem_getir(islem_id))

    def olustur(self, veri: IslemOlusturGirdi) -> IslemCikti:
        # Hem nakit/banka hem kredi hesaplarında gelir ve gider desteklenir;
        # kredi hesabında gelir bakiyeyi artırarak borcu azaltır.
        hesap = HesapServisi(self.db, self.kullanici_id).aktif_hesap_dogrula(
            veri.hesap_id
        )
        kategori = KategoriServisi(
            self.db, self.kullanici_id
        ).aktif_kategori_dogrula(veri.kategori_id)

        islem = IslemDB(
            kullanici_id=self.kullanici_id,
            hesap_id=hesap.id,
            hesap_adi_anlik=hesap.ad,
            kategori_id=kategori.id,
            kategori_adi_anlik=kategori.ad,
            tur=kategori.tur,
            kaynak="elle",
            tutar_kurus=veri.tutar_kurus,
            tarih=veri.tarih,
            aciklama=veri.aciklama,
            olusturma_zamani=datetime.now(timezone.utc).isoformat(),
        )
        self.db.add(islem)
        self.db.commit()
        return self._ciktisina_cevir(self._islem_getir(islem.id))

    def guncelle(self, islem_id: int, veri: IslemGuncelleGirdi) -> IslemCikti:
        islem = self._islem_getir(islem_id)
        if islem.tur == "kredi_odemesi":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Geçmiş kredi ödemesi kayıtları düzenlenemez",
            )

        hesap = HesapServisi(self.db, self.kullanici_id).aktif_hesap_dogrula(
            veri.hesap_id
        )
        kategori = KategoriServisi(
            self.db, self.kullanici_id
        ).aktif_kategori_dogrula(veri.kategori_id)

        islem.hesap_id = hesap.id
        islem.hesap_adi_anlik = hesap.ad
        islem.kategori_id = kategori.id
        islem.kategori_adi_anlik = kategori.ad
        islem.tur = kategori.tur
        islem.tutar_kurus = veri.tutar_kurus
        islem.tarih = veri.tarih
        islem.aciklama = veri.aciklama
        self.db.commit()
        return self._ciktisina_cevir(self._islem_getir(islem.id))

    def sil(self, islem_id: int) -> None:
        islem = self._islem_getir(islem_id)
        if islem.tur == "kredi_odemesi":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Geçmiş kredi ödemesi kayıtları silinemez",
            )
        self.db.delete(islem)
        self.db.commit()
