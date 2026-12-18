export const AZAMI_TUTAR_KURUS = 1_000_000_000_000n;
export const AZAMI_FAIZ_ORANI_BP = 10_000n;

function ondalikMetniOlcekle(
  metin: string,
  enKucuk: bigint,
  enBuyuk: bigint,
): number | null {
  const temiz = metin.trim();
  if (!/^\d+(,\d{1,2})?$/.test(temiz)) {
    return null;
  }
  const [tamParca, ondalikParca = ''] = temiz.split(',');
  try {
    const deger =
      BigInt(tamParca) * 100n + BigInt((ondalikParca + '00').slice(0, 2));
    if (deger < enKucuk || deger > enBuyuk) {
      return null;
    }
    return Number(deger);
  } catch {
    return null;
  }
}

/**
 * Türkçe ondalık tutar girişini ("12,50") pozitif kuruş tamsayısına çevirir.
 * Geçersiz biçimlerde, sıfır/negatif değerlerde ve taşma sınırının üstünde `null` döner.
 */
export function kurusaCevir(metin: string): number | null {
  return ondalikMetniOlcekle(metin, 1n, AZAMI_TUTAR_KURUS);
}

/**
 * Ekstre veya asgari ödeme gibi sıfır da olabilen alanları kuruşa çevirir.
 */
export function sifirVeyaPozitifKurusaCevir(metin: string): number | null {
  return ondalikMetniOlcekle(metin, 0n, AZAMI_TUTAR_KURUS);
}

/**
 * Türkçe yüzde girişini ("3,00" veya "3,75") baz puana (300 / 375 bp) çevirir.
 */
export function faizOraniBpCevir(metin: string): number | null {
  return ondalikMetniOlcekle(metin, 0n, AZAMI_FAIZ_ORANI_BP);
}

/**
 * Baz puan cinsinden faiz oranını "%3,00" biçiminde gösterir.
 */
export function bpYuzdeBicimle(bp: number): string {
  return `%${bpGirdiMetnineCevir(bp)}`;
}

/**
 * Baz puanı form girişi için "3,00" biçimine çevirir.
 */
export function bpGirdiMetnineCevir(bp: number): string {
  const mutlak = Math.max(0, Math.trunc(bp));
  const ondalik = mutlak % 100;
  const tam = (mutlak - ondalik) / 100;
  return `${tam},${String(ondalik).padStart(2, '0')}`;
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
