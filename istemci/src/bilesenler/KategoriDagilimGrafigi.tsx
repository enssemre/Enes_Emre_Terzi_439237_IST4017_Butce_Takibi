import type { KategoriAylikToplam } from '../tipler.ts';
import { tlBicimle } from '../yardimcilar/paraFormat.ts';
import { kategoriDagiliminiHesapla } from '../yardimcilar/raporYardimcilari.ts';

interface KategoriDagilimGrafigiProps {
  kategoriler: KategoriAylikToplam[];
}

export function KategoriDagilimGrafigi({
  kategoriler,
}: KategoriDagilimGrafigiProps) {
  const { toplamGiderKurus, kalemler } =
    kategoriDagiliminiHesapla(kategoriler);

  if (kalemler.length === 0) {
    return (
      <p className="bilgi">
        Seçili ay için gider veya kredi faizi kaydı bulunmuyor. Harcama
        eklediğinizde kategori dağılım grafiği ve tablosu burada görünecektir.
      </p>
    );
  }

  return (
    <div className="dagilim-kapsayici">
      <div
        className="yigin-grafik"
        role="img"
        aria-label="Kategori bazında aylık harcama dağılım grafiği"
      >
        {kalemler.map((kalem) => (
          <div
            key={`${kalem.tur}-${kalem.kategoriId ?? kalem.kategoriAdi}`}
            className="yigin-dilim"
            style={{
              width: `${kalem.payYuzdesi}%`,
              backgroundColor: kalem.renk,
            }}
            title={`${kalem.kategoriAdi}: ${tlBicimle(kalem.toplamKurus)} (%${kalem.payYuzdesi.toFixed(1).replace('.', ',')})`}
          />
        ))}
      </div>

      <ul className="grafik-lejant">
        {kalemler.map((kalem) => (
          <li
            key={`lejant-${kalem.tur}-${kalem.kategoriId ?? kalem.kategoriAdi}`}
            className="lejant-ogesi"
          >
            <span
              className="renk-nokta"
              style={{ backgroundColor: kalem.renk }}
              aria-hidden="true"
            />
            <span>
              {kalem.kategoriAdi} (%
              {kalem.payYuzdesi.toFixed(1).replace('.', ',')})
            </span>
          </li>
        ))}
      </ul>

      <div className="tablo-kapsayici">
        <table className="rapor-tablo">
          <thead>
            <tr>
              <th>Kategori</th>
              <th>Tür</th>
              <th>Tutar</th>
              <th>Pay</th>
            </tr>
          </thead>
          <tbody>
            {kalemler.map((kalem) => (
              <tr
                key={`satir-${kalem.tur}-${kalem.kategoriId ?? kalem.kategoriAdi}`}
              >
                <td>
                  <span
                    className="renk-nokta"
                    style={{ backgroundColor: kalem.renk }}
                    aria-hidden="true"
                  />{' '}
                  {kalem.kategoriAdi}
                  {kalem.tur === 'kredi_faizi' && (
                    <span className="rozet rozet-tehlike">Ayrı Faiz Kalemi</span>
                  )}
                  {kalem.kategoriArsivliMi && (
                    <span className="rozet rozet-uyari">Arşivli</span>
                  )}
                  {kalem.kategoriSilindiMi && (
                    <span className="rozet rozet-uyari">Silinmiş</span>
                  )}
                </td>
                <td>{kalem.tur === 'kredi_faizi' ? 'Kredi Faizi' : 'Gider'}</td>
                <td>
                  <strong>{tlBicimle(kalem.toplamKurus)}</strong>
                </td>
                <td>
                  <div className="pay-hucresi">
                    <span>%{kalem.payYuzdesi.toFixed(1).replace('.', ',')}</span>
                    <div className="cubuk mini-cubuk" aria-hidden="true">
                      <div
                        className="cubuk-dolu"
                        style={{
                          width: `${Math.min(100, kalem.payYuzdesi)}%`,
                          backgroundColor: kalem.renk,
                        }}
                      />
                    </div>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <th colSpan={2}>Toplam Aylık Gider</th>
              <th>{tlBicimle(toplamGiderKurus)}</th>
              <th>%100,0</th>
            </tr>
          </tfoot>
        </table>
      </div>
    </div>
  );
}
