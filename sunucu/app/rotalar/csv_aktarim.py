"""E4 CSV dışa aktarma, banka ekstresi önizleme ve atomik içe aktarma rotaları."""

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from app.bagimliliklar import kullanici_gerekli
from app.modeller import (
    CsvIceAktarCikti,
    CsvIceAktarGirdi,
    CsvOnizlemeCikti,
    IslemTuru,
)
from app.orm_modeller import KullaniciDB
from app.servisler.csv_servisi import AZAMI_CSV_BOYUT_BAYT, CsvServisi
from app.veritabani import get_db

router = APIRouter(prefix="/csv", tags=["csv"])

CSV_OKUMA_PARCA_BOYUTU = 64 * 1024  # 64 KB


async def _sinirli_dosya_oku(
    dosya: UploadFile, azami_bayt: int = AZAMI_CSV_BOYUT_BAYT
) -> bytes:
    """Yüklenen CSV dosyasını parça parça okuyarak boyut sınırını belleğe almadan uygular."""
    parcalar: list[bytes] = []
    toplam_bayt = 0
    try:
        while True:
            kalan = (azami_bayt + 1) - toplam_bayt
            if kalan <= 0:
                raise HTTPException(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    detail="CSV dosyası en fazla 2 MB olabilir",
                )
            parca = await dosya.read(min(CSV_OKUMA_PARCA_BOYUTU, kalan))
            if not parca:
                break
            toplam_bayt += len(parca)
            if toplam_bayt > azami_bayt:
                raise HTTPException(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    detail="CSV dosyası en fazla 2 MB olabilir",
                )
            parcalar.append(parca)
    finally:
        await dosya.close()
    return b"".join(parcalar)


def _csv_servisi(
    kullanici: KullaniciDB = Depends(kullanici_gerekli),
    db: Session = Depends(get_db),
) -> CsvServisi:
    return CsvServisi(db, kullanici_id=kullanici.id)


@router.get("/disa-aktar")
def csv_disa_aktar(
    baslangic: str | None = Query(default=None),
    bitis: str | None = Query(default=None),
    hesap_id: int | None = Query(default=None, alias="hesapId", gt=0),
    kategori_id: int | None = Query(default=None, alias="kategoriId", gt=0),
    tur: IslemTuru | None = Query(default=None),
    servis: CsvServisi = Depends(_csv_servisi),
) -> Response:
    csv_icerik = servis.disa_aktar(
        baslangic=baslangic,
        bitis=bitis,
        hesap_id=hesap_id,
        kategori_id=kategori_id,
        tur=tur,
    )
    return Response(
        content=csv_icerik,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="islemler.csv"'},
    )


@router.post("/onizle", response_model=CsvOnizlemeCikti)
async def csv_onizle(
    dosya: UploadFile = File(...),
    hesap_id: int = Form(..., alias="hesapId", gt=0),
    tarih_sutunu: str = Form(..., alias="tarihSutunu"),
    tutar_sutunu: str = Form(..., alias="tutarSutunu"),
    aciklama_sutunu: str = Form(..., alias="aciklamaSutunu"),
    tur_sutunu: str | None = Form(default=None, alias="turSutunu"),
    kategori_sutunu: str | None = Form(default=None, alias="kategoriSutunu"),
    ayirici: str | None = Form(default=None),
    varsayilan_gider_kategori_id: int | None = Form(
        default=None, alias="varsayilanGiderKategoriId", gt=0
    ),
    varsayilan_gelir_kategori_id: int | None = Form(
        default=None, alias="varsayilanGelirKategoriId", gt=0
    ),
    servis: CsvServisi = Depends(_csv_servisi),
) -> CsvOnizlemeCikti:
    icerik = await _sinirli_dosya_oku(dosya)
    return servis.onizle(
        icerik=icerik,
        hesap_id=hesap_id,
        tarih_sutunu=tarih_sutunu,
        tutar_sutunu=tutar_sutunu,
        aciklama_sutunu=aciklama_sutunu,
        tur_sutunu=tur_sutunu,
        kategori_sutunu=kategori_sutunu,
        ayirici=ayirici,
        varsayilan_gider_kategori_id=varsayilan_gider_kategori_id,
        varsayilan_gelir_kategori_id=varsayilan_gelir_kategori_id,
    )


@router.post(
    "/ice-aktar",
    response_model=CsvIceAktarCikti,
    status_code=status.HTTP_201_CREATED,
)
def csv_ice_aktar(
    veri: CsvIceAktarGirdi,
    servis: CsvServisi = Depends(_csv_servisi),
) -> CsvIceAktarCikti:
    return servis.ice_aktar(veri)
