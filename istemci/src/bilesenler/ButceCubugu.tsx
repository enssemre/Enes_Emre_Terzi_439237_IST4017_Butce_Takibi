import { tlBicimle } from '../yardimcilar/paraFormat.ts';

interface ButceCubuguProps {
  harcanan: number;
  sinir: number;
}

/**
 * Gider bütçesi doluluk çubuğu (%80 üstü turuncu, %100 üstü kırmızı; düz CSS).
 */
export function ButceCubugu({ harcanan, sinir }: ButceCubuguProps) {
  const guvenliSinir = sinir > 0 ? sinir : 1;
  const yuzde = Math.floor((harcanan * 100) / guvenliSinir);
  const sinif = yuzde >= 100 ? 'asildi' : yuzde >= 80 ? 'uyari' : 'normal';
  const genislik = yuzde > 100 ? 100 : yuzde;

  return (
    <div className="butce-cubuk-kapsayici">
      <div className="cubuk" aria-label={`Bütçenin yüzde ${yuzde}'i`}>
        <div
          className={`cubuk-dolu ${sinif}`}
          style={{ width: `${genislik}%` }}
        />
      </div>
      <span className="butce-cubuk-metin">
        {tlBicimle(harcanan)} / {tlBicimle(sinir)} (%{yuzde})
      </span>
    </div>
  );
}
