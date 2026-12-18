import type { IslemTuru, KategoriAylikToplam } from '../tipler.ts';

export type ButceSeviyesi = 'normal' | 'uyari' | 'asildi';

export interface ButceDurumOzeti {
  yuzde: number;
  seviye: ButceSeviyesi;
  genislik: number;
  durumMetni: string | null;
}

export interface KategoriDagilimKalemi {
  kategoriId: number | null;
  kategoriAdi: string;
  kategoriSilindiMi: boolean;
  kategoriArsivliMi: boolean;
  tur: IslemTuru;
  toplamKurus: number;
  payYuzdesi: number;
  renk: string;
}

export interface KategoriDagilimOzeti {
  toplamGiderKurus: number;
  kalemler: KategoriDagilimKalemi[];
}

const DAGILIM_RENKLERI = [
  '#1d4ed8',
  '#0f766e',
  '#7c3aed',
  '#d97706',
  '#0284c7',
  '#4f46e5',
  '#059669',
  '#64748b',
];

const KREDI_FAIZI_RENGI = '#b91c1c';

/**
 * `YYYY-AA` ay değerini belirtilen ay sayısı kadar ileri (+) veya geri (-) kaydırır.
 */
export function ayDegistir(ay: string, fark: number): string {
  const eslesme = /^(\d{4})-(\d{2})$/.exec(ay.trim());
  if (!eslesme) return ay;
  const yil = Number(eslesme[1]);
  const ayIndeksi = Number(eslesme[2]) - 1 + fark;
  const yeniYil = yil + Math.floor(ayIndeksi / 12);
  const yeniAy = ((ayIndeksi % 12) + 12) % 12;
  return `${String(yeniYil).padStart(4, '0')}-${String(yeniAy + 1).padStart(2, '0')}`;
}

/**
 * Aylık bütçe kullanım yüzdesini ve renk seviyesini (%80 turuncu, %100 kırmızı) hesaplar.
 */
export function butceDurumuHesapla(
  harcanan: number,
  sinir: number,
): ButceDurumOzeti {
  const guvenliSinir = sinir > 0 ? sinir : 1;
  const yuzde = Math.max(0, Math.floor((harcanan * 100) / guvenliSinir));
  const seviye: ButceSeviyesi =
    yuzde >= 100 ? 'asildi' : yuzde >= 80 ? 'uyari' : 'normal';
  const genislik = Math.min(100, yuzde);
  const durumMetni =
    seviye === 'asildi'
      ? 'Bütçe Aşıldı'
      : seviye === 'uyari'
        ? 'Sınıra Yaklaşıldı'
        : null;
  return { yuzde, seviye, genislik, durumMetni };
}

/**
 * Aylık rapordan yalnızca gider ve kredi faizi satırlarını alarak dağılım paylarını hesaplar.
 */
export function kategoriDagiliminiHesapla(
  kategoriler: KategoriAylikToplam[],
): KategoriDagilimOzeti {
  const giderSatirlari = kategoriler.filter(
    (k) =>
      (k.tur === 'gider' || k.tur === 'kredi_faizi') && k.toplamKurus > 0,
  );
  const toplamGiderKurus = giderSatirlari.reduce(
    (toplam, k) => toplam + k.toplamKurus,
    0,
  );

  let renkIndeksi = 0;
  const kalemler: KategoriDagilimKalemi[] = giderSatirlari.map((k) => {
    const payYuzdesi =
      toplamGiderKurus > 0
        ? Math.round((k.toplamKurus * 1000) / toplamGiderKurus) / 10
        : 0;
    const renk =
      k.tur === 'kredi_faizi'
        ? KREDI_FAIZI_RENGI
        : DAGILIM_RENKLERI[renkIndeksi++ % DAGILIM_RENKLERI.length];
    return {
      kategoriId: k.kategoriId,
      kategoriAdi: k.kategoriAdi,
      kategoriSilindiMi: k.kategoriSilindiMi,
      kategoriArsivliMi: k.kategoriArsivliMi,
      tur: k.tur,
      toplamKurus: k.toplamKurus,
      payYuzdesi,
      renk,
    };
  });

  return { toplamGiderKurus, kalemler };
}
