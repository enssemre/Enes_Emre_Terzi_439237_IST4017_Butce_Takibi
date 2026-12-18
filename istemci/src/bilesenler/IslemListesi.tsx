import { Link } from 'react-router';
import type { Islem } from '../tipler.ts';
import { tlBicimle } from '../yardimcilar/paraFormat.ts';

interface IslemListesiProps {
  islemler: Islem[];
  onSil: (islemId: number) => Promise<void>;
}

export function IslemListesi({ islemler, onSil }: IslemListesiProps) {
  if (islemler.length === 0) {
    return (
      <p className="bilgi">
        Seçilen süzgeçlere uygun işlem kaydı bulunamadı.
      </p>
    );
  }

  return (
    <ul className="liste-kutusu">
      {islemler.map((islem) => (
        <li key={islem.id} className="liste-ogesi">
          <div>
            <div>
              <strong>{islem.tarih}</strong> ·{' '}
              <span
                className={
                  islem.kategoriSilindiMi ? 'rozet rozet-uyari' : 'rozet'
                }
              >
                {islem.kategoriAdi}
              </span>
              {islem.kategoriArsivliMi && (
                <span className="rozet rozet-uyari">Arşivli Kategori</span>
              )}
              <span className="rozet">{islem.tur}</span>
              {islem.eksiBakiyeUyari && (
                <span className="rozet rozet-tehlike">Eksi Bakiye</span>
              )}
              {islem.asgariAltiUyari && (
                <span className="rozet rozet-uyari">Asgari Altı Ödeme</span>
              )}
            </div>
            <div className="bilgi">
              {islem.hesapAdi} — {islem.aciklama || 'Açıklama yok'}
            </div>
          </div>

          <div className="eylem-grubu">
            <strong
              className={
                islem.tur === 'gelir' ? 'metin-basari' : 'metin-tehlike'
              }
            >
              {islem.tur === 'gelir' ? '+' : '-'}
              {tlBicimle(islem.tutarKurus)}
            </strong>
            {islem.tur !== 'kredi_odemesi' && islem.tur !== 'kredi_faizi' && (
              <>
                <Link
                  to={`/islemler/${islem.id}`}
                  className="dugme-ikincil baglanti-ikincil"
                >
                  Düzenle
                </Link>
                <button
                  type="button"
                  className="dugme-tehlike"
                  onClick={() => void onSil(islem.id)}
                >
                  Sil
                </button>
              </>
            )}
          </div>
        </li>
      ))}
    </ul>
  );
}
