import type { CsvOnizlemeSatiri } from '../tipler.ts';

export interface SutunEslestirmeOnerisi {
  tarihSutunu: string;
  tutarSutunu: string;
  aciklamaSutunu: string;
  turSutunu: string;
  kategoriSutunu: string;
}

function anahtarNormalize(metin: string): string {
  return metin
    .trim()
    .replace(/İ/g, 'i')
    .replace(/I/g, 'ı')
    .toLowerCase()
    .replace(/ç/g, 'c')
    .replace(/ğ/g, 'g')
    .replace(/ı/g, 'i')
    .replace(/ö/g, 'o')
    .replace(/ş/g, 's')
    .replace(/ü/g, 'u')
    .replace(/[^a-z0-9]+/g, ' ')
    .trim();
}

export function csvAyiriciTahminEt(metin: string): ',' | ';' | '\t' {
  const temiz = metin.replace(/^\uFEFF/, '');
  const ilkSatir = temiz.split(/\r?\n/).find((s) => s.trim().length > 0) ?? '';
  let noktali = 0;
  let virgul = 0;
  let sekme = 0;
  let tirnakIcinde = false;

  for (const karakter of ilkSatir) {
    if (karakter === '"') {
      tirnakIcinde = !tirnakIcinde;
    } else if (!tirnakIcinde) {
      if (karakter === ';') noktali += 1;
      else if (karakter === ',') virgul += 1;
      else if (karakter === '\t') sekme += 1;
    }
  }

  if (noktali >= virgul && noktali >= sekme && noktali > 0) return ';';
  if (sekme > virgul && sekme > noktali) return '\t';
  return ',';
}

export function csvSatirAyristir(
  satir: string,
  ayirici: ',' | ';' | '\t',
): string[] {
  const hucreler: string[] = [];
  let guncel = '';
  let tirnakIcinde = false;

  for (let i = 0; i < satir.length; i += 1) {
    const ch = satir[i];
    if (ch === '"') {
      if (tirnakIcinde && satir[i + 1] === '"') {
        guncel += '"';
        i += 1;
      } else {
        tirnakIcinde = !tirnakIcinde;
      }
    } else if (ch === ayirici && !tirnakIcinde) {
      hucreler.push(guncel.trim());
      guncel = '';
    } else {
      guncel += ch;
    }
  }
  hucreler.push(guncel.trim());
  return hucreler;
}

export function csvBasliklariOku(
  metin: string,
  ayirici?: ',' | ';' | '\t',
): { ayirici: ',' | ';' | '\t'; basliklar: string[] } {
  const secilenAyirici = ayirici ?? csvAyiriciTahminEt(metin);
  const temiz = metin.replace(/^\uFEFF/, '');
  const ilkSatir = temiz.split(/\r?\n/).find((s) => s.trim().length > 0) ?? '';
  if (!ilkSatir) {
    return { ayirici: secilenAyirici, basliklar: [] };
  }
  const basliklar = csvSatirAyristir(ilkSatir, secilenAyirici).filter(Boolean);
  return { ayirici: secilenAyirici, basliklar };
}

export function varsayilanSutunEslestirmeOner(
  basliklar: string[],
): SutunEslestirmeOnerisi {
  const eslesmeBul = (adaylar: string[]): string => {
    for (const baslik of basliklar) {
      const norm = anahtarNormalize(baslik);
      if (adaylar.some((a) => norm === a || norm.includes(a))) {
        return baslik;
      }
    }
    return '';
  };

  return {
    tarihSutunu:
      eslesmeBul(['tarih', 'islem tarihi', 'date', 'valur']) ||
      basliklar[0] ||
      '',
    tutarSutunu:
      eslesmeBul(['tutar', 'miktar', 'amount', 'tutar tl']) ||
      basliklar[1] ||
      '',
    aciklamaSutunu:
      eslesmeBul(['aciklama', 'detay', 'description', 'islem aciklamasi']) ||
      basliklar[2] ||
      '',
    turSutunu: eslesmeBul(['tur', 'tip', 'yon', 'type', 'borc alacak']),
    kategoriSutunu: eslesmeBul(['kategori', 'category']),
  };
}

/**
 * Karar 1 gereği yalnızca `aktarilabilir` satırlar önizlemede seçilebilir.
 */
export function secilebilirSatirNolari(satirlar: CsvOnizlemeSatiri[]): number[] {
  return satirlar
    .filter((s) => s.durum === 'aktarilabilir' && s.secilebilirMi)
    .map((s) => s.satirNo);
}
