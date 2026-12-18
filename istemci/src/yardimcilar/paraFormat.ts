export const AZAMI_TUTAR_KURUS = 1_000_000_000_000n;

/**
 * Türkçe ondalık tutar girişini ("12,50") pozitif kuruş tamsayısına çevirir.
 * Geçersiz biçimlerde, sıfır/negatif değerlerde ve taşma sınırının üstünde `null` döner.
 */
export function kurusaCevir(metin: string): number | null {
  const temiz = metin.trim();
  if (!/^\d+(,\d{1,2})?$/.test(temiz)) {
    return null;
  }
  const [tlParca, kurusParca = ''] = temiz.split(',');
  try {
    const kurusBig =
      BigInt(tlParca) * 100n + BigInt((kurusParca + '00').slice(0, 2));
    if (kurusBig <= 0n || kurusBig > AZAMI_TUTAR_KURUS) {
      return null;
    }
    return Number(kurusBig);
  } catch {
    return null;
  }
}

/**
 * Kuruş cinsinden tamsayı tutarı "TL,kuruş TL" biçiminde gösterir;
 * eksi bakiyeleri "-125,50 TL" olarak doğru biçimlendirir.
 */
export function tlBicimle(kurus: number): string {
  const isaret = kurus < 0 ? '-' : '';
  const mutlak = Math.abs(Math.trunc(kurus));
  const kurusKismi = mutlak % 100;
  const tlKismi = (mutlak - kurusKismi) / 100;
  return `${isaret}${tlKismi},${String(kurusKismi).padStart(2, '0')} TL`;
}

/**
 * Kuruş tutarını form girişlerinde düzenlenebilir "12,50" biçimine çevirir.
 */
export function kurusuGirdiMetnineCevir(kurus: number): string {
  const mutlak = Math.abs(Math.trunc(kurus));
  const kurusKismi = mutlak % 100;
  const tlKismi = (mutlak - kurusKismi) / 100;
  return `${tlKismi},${String(kurusKismi).padStart(2, '0')}`;
}
