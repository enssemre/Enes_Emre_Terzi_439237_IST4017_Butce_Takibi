import { useState } from 'react';
import { Link } from 'react-router';
import type { Islem, IslemTuru } from '../tipler.ts';
import { tlBicimle } from '../yardimcilar/paraFormat.ts';

interface IslemListesiProps {
  islemler: Islem[];
  onSil: (islemId: number) => Promise<void>;
  siliniyorId: number | null;
  aktifFiltreVar: boolean;
  onFiltreleriTemizle?: () => void;
}

function turEtiketi(tur: IslemTuru): string {
  switch (tur) {
    case 'gelir':
      return 'Gelir';
    case 'gider':
      return 'Gider';
    case 'kredi_odemesi':
      return 'Kredi Ödemesi';
    case 'kredi_faizi':
      return 'Kredi Faizi';
  }
}

function turRozetSinifi(tur: IslemTuru): string {
  switch (tur) {
    case 'gelir':
      return 'rozet rozet-basari';
    case 'gider':
      return 'rozet rozet-tehlike';
    case 'kredi_odemesi':
      return 'rozet rozet-bilgi';
    case 'kredi_faizi':
      return 'rozet rozet-uyari';
  }
}

function tutarSinifi(tur: IslemTuru): string {
  if (tur === 'gelir') return 'metin-basari';
  if (tur === 'kredi_odemesi') return 'metin-ikincil';
  return 'metin-tehlike';
}

function duzenlenebilirMi(tur: IslemTuru): boolean {
  return tur !== 'kredi_odemesi' && tur !== 'kredi_faizi';
}

export function IslemListesi({
  islemler,
  onSil,
  siliniyorId,
  aktifFiltreVar,
  onFiltreleriTemizle,
}: IslemListesiProps) {
  const [onayBekleyenId, setOnayBekleyenId] = useState<number | null>(null);

  async function silOnayla(islemId: number) {
    if (siliniyorId !== null) return;
    await onSil(islemId);
    setOnayBekleyenId((onceki) => (onceki === islemId ? null : onceki));
  }

  if (islemler.length === 0) {
    return (
      <div className="bos-durum-kutusu" role="status">
        <p className="bilgi">
          {aktifFiltreVar
            ? 'Seçilen süzgeçlere uygun işlem kaydı bulunamadı.'
            : 'Henüz kayıtlı işlem bulunmuyor. İlk gelir veya gider kaydınızı ekleyebilirsiniz.'}
        </p>
        {aktifFiltreVar && onFiltreleriTemizle ? (
          <button
            type="button"
            className="dugme-ikincil"
            onClick={onFiltreleriTemizle}
          >
            Süzgeçleri Temizle
          </button>
        ) : (
          <Link to="/islemler/yeni" className="baglanti-dugme">
            + Yeni İşlem Ekle
          </Link>
        )}
      </div>
    );
  }

  function eylemHucreRender(islem: Islem) {
    if (!duzenlenebilirMi(islem.tur)) {
      return <span className="bilgi islem-kilit-notu">Kredi kaydı</span>;
    }

    const buSatirSiliniyor = siliniyorId === islem.id;
    const onayAcik = onayBekleyenId === islem.id;

    if (onayAcik) {
      return (
        <div
          className="islem-satir-onay"
          role="group"
          aria-label="Silme onayı"
        >
          <span className="islem-onay-metin">Silinsin mi?</span>
          <button
            type="button"
            className="dugme-tehlike dugme-kucuk"
            disabled={siliniyorId !== null}
            onClick={() => void silOnayla(islem.id)}
          >
            {buSatirSiliniyor ? 'Siliniyor…' : 'Evet, Sil'}
          </button>
          <button
            type="button"
            className="dugme-ikincil dugme-kucuk"
            disabled={buSatirSiliniyor}
            onClick={() => setOnayBekleyenId(null)}
          >
            Vazgeç
          </button>
        </div>
      );
    }

    return (
      <div className="eylem-grubu islem-eylem-grubu">
        <Link
          to={`/islemler/${islem.id}`}
          className="dugme-ikincil dugme-kucuk baglanti-ikincil"
        >
          Düzenle
        </Link>
        <button
          type="button"
          className="dugme-tehlike dugme-kucuk"
          disabled={siliniyorId !== null}
          onClick={() => setOnayBekleyenId(islem.id)}
        >
          Sil
        </button>
      </div>
    );
  }

  function uyariRozetleri(islem: Islem) {
    if (
      !islem.kategoriArsivliMi &&
      !islem.eksiBakiyeUyari &&
      !islem.asgariAltiUyari
    ) {
      return null;
    }
    return (
      <div className="islem-uyari-satiri">
        {islem.kategoriArsivliMi && (
          <span className="rozet rozet-uyari">Arşivli Kategori</span>
        )}
        {islem.eksiBakiyeUyari && (
          <span className="rozet rozet-tehlike">Eksi Bakiye</span>
        )}
        {islem.asgariAltiUyari && (
          <span className="rozet rozet-uyari">Asgari Altı Ödeme</span>
        )}
      </div>
    );
  }

  return (
    <>
      <div className="islem-tablo-kapsayici">
        <table className="rapor-tablo islem-tablo">
          <thead>
            <tr>
              <th>Tarih</th>
              <th>Açıklama</th>
              <th>Kategori</th>
              <th>Hesap</th>
              <th>Tür</th>
              <th className="tutar-hucresi">Tutar</th>
              <th className="islem-eylem-baslik">İşlemler</th>
            </tr>
          </thead>
          <tbody>
            {islemler.map((islem) => (
              <tr key={islem.id}>
                <td className="islem-tarih-hucresi">{islem.tarih}</td>
                <td>
                  <div className="islem-aciklama">
                    {islem.aciklama || (
                      <span className="bilgi">Açıklama yok</span>
                    )}
                  </div>
                  {uyariRozetleri(islem)}
                </td>
                <td>
                  {islem.tur === 'kredi_faizi' &&
                  islem.kategoriAdi === 'Kredi Faizi' ? (
                    <span className="bilgi">Dönem faizi</span>
                  ) : islem.tur === 'kredi_odemesi' &&
                    islem.kategoriAdi === 'Kredi Ödemesi' ? (
                    <span className="bilgi">Kart borcu ödemesi</span>
                  ) : (
                    <span
                      className={
                        islem.kategoriSilindiMi ? 'rozet rozet-uyari' : 'rozet'
                      }
                    >
                      {islem.kategoriAdi}
                    </span>
                  )}
                </td>
                <td>{islem.hesapAdi}</td>
                <td>
                  <span className={turRozetSinifi(islem.tur)}>
                    {turEtiketi(islem.tur)}
                  </span>
                </td>
                <td className="tutar-hucresi">
                  <strong className={tutarSinifi(islem.tur)}>
                    {islem.tur === 'gelir' ? '+' : '-'}
                    {tlBicimle(islem.tutarKurus)}
                  </strong>
                </td>
                <td className="islem-eylem-hucresi">
                  {eylemHucreRender(islem)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="islem-mobil-listesi" aria-label="İşlem listesi">
        {islemler.map((islem) => (
          <article key={`mobil-${islem.id}`} className="islem-mobil-kart">
            <div className="islem-mobil-ust">
              <span className="islem-tarih-hucresi">{islem.tarih}</span>
              <strong className={tutarSinifi(islem.tur)}>
                {islem.tur === 'gelir' ? '+' : '-'}
                {tlBicimle(islem.tutarKurus)}
              </strong>
            </div>

            <div className="islem-aciklama">
              {islem.aciklama || <span className="bilgi">Açıklama yok</span>}
            </div>

            <div className="islem-mobil-meta">
              <span className={turRozetSinifi(islem.tur)}>
                {turEtiketi(islem.tur)}
              </span>
              {islem.kategoriAdi !== turEtiketi(islem.tur) && (
                <span
                  className={
                    islem.kategoriSilindiMi ? 'rozet rozet-uyari' : 'rozet'
                  }
                >
                  {islem.kategoriAdi}
                </span>
              )}
              <span className="bilgi">{islem.hesapAdi}</span>
            </div>

            {uyariRozetleri(islem)}

            <div className="islem-mobil-alt">{eylemHucreRender(islem)}</div>
          </article>
        ))}
      </div>
    </>
  );
}
