/**
 * Türkçe ondalık tutar girişini ("12,50") pozitif kuruş tamsayısına çevirir.
 * Geçersiz biçimlerde ve sıfır/negatif değerlerde `null` döner.
 */
export function kurusaCevir(metin: string): number | null {
  const temiz = metin.trim();
  if (!/^\d+(,\d{1,2})?$/.test(temiz)) {
    return null;
  }
  const [tlParca, kurusParca = ''] = temiz.split(',');
  const sayi = Number(tlParca) * 100 + Number((kurusParca + '00').slice(0, 2));
  return Number.isSafeInteger(sayi) && sayi > 0 ? sayi : null;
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
