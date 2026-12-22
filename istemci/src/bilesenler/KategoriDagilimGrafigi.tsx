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

  // Düz CSS conic-gradient pasta dilimleri için kümülatif yüzdeler hesaplanır;
  // son dilim yuvarlama boşluğu bırakmamak için %100 ile kapatılır.
  let kumulatifKurus = 0;
  const pastaDuraklari = kalemler.map((kalem, indeks) => {
    const baslangic =
      toplamGiderKurus > 0 ? (kumulatifKurus * 100) / toplamGiderKurus : 0;
    kumulatifKurus += kalem.toplamKurus;
    const bitis =
      indeks === kalemler.length - 1
        ? 100
        : toplamGiderKurus > 0
          ? (kumulatifKurus * 100) / toplamGiderKurus
          : 0;
    return `${kalem.renk} ${baslangic.toFixed(2)}% ${bitis.toFixed(2)}%`;
  });
  const pastaArkaplan = `conic-gradient(${pastaDuraklari.join(', ')})`;

  return (
    <div className="dagilim-kapsayici">
      <div className="pasta-bolumu">
        <div className="pasta-grafik-alani">
          <div
            className="pasta-grafik"
            style={{ background: pastaArkaplan }}
            role="img"
            aria-label={`Kategori bazında aylık harcama pasta grafiği. ${kalemler.length} kalem, toplam gider ${tlBicimle(toplamGiderKurus)}.`}
          />
          <p className="pasta-toplam">
            <span>Toplam Gider</span>
            <strong>{tlBicimle(toplamGiderKurus)}</strong>
          </p>
        </div>

        <ul className="pasta-lejant" aria-label="Kategori renk açıklamaları">
          {kalemler.map((kalem) => (
            <li
              key={`lejant-${kalem.tur}-${kalem.kategoriId ?? kalem.kategoriAdi}`}
              className="pasta-lejant-oge"
            >
              <span className="pasta-lejant-sol">
                <span
                  className="renk-nokta"
                  style={{ backgroundColor: kalem.renk }}
                  aria-hidden="true"
                />
                <span className="pasta-lejant-ad">
                  {kalem.kategoriAdi}
                  {kalem.tur === 'kredi_faizi' && (
                    <span className="rozet rozet-tehlike">Ayrı Faiz</span>
                  )}
                  {kalem.kategoriArsivliMi && (
                    <span className="rozet rozet-uyari">Arşivli</span>
                  )}
                  {kalem.kategoriSilindiMi && (
                    <span className="rozet rozet-uyari">Silinmiş</span>
                  )}
                </span>
              </span>
              <span className="pasta-lejant-sag">
                <strong>{tlBicimle(kalem.toplamKurus)}</strong>
                <span className="bilgi">
                  %{kalem.payYuzdesi.toFixed(1).replace('.', ',')}
                </span>
              </span>
            </li>
          ))}
        </ul>
      </div>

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
