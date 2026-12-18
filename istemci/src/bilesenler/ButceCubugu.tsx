import { tlBicimle } from '../yardimcilar/paraFormat.ts';
import { butceDurumuHesapla } from '../yardimcilar/raporYardimcilari.ts';

interface ButceCubuguProps {
  harcanan: number;
  sinir: number;
}

/**
 * Gider bütçesi doluluk çubuğu (%80 seviyesi turuncu, %100 seviyesi kırmızı; düz CSS).
 */
export function ButceCubugu({ harcanan, sinir }: ButceCubuguProps) {
  const { yuzde, seviye, genislik, durumMetni } = butceDurumuHesapla(
    harcanan,
    sinir,
  );

  return (
    <div className="butce-cubuk-kapsayici">
      <div className="cubuk" aria-label={`Bütçenin yüzde ${yuzde}'i`}>
        <div
          className={`cubuk-dolu ${seviye}`}
          style={{ width: `${genislik}%` }}
        />
      </div>
      <div className="butce-cubuk-alt">
        <span className="butce-cubuk-metin">
          {tlBicimle(harcanan)} / {tlBicimle(sinir)} (%{yuzde})
        </span>
        {durumMetni && (
          <span
            className={`rozet ${
              seviye === 'asildi' ? 'rozet-tehlike' : 'rozet-uyari'
            }`}
          >
            {durumMetni}
          </span>
        )}
      </div>
    </div>
  );
}
