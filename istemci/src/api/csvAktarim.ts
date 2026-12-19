import type {
  CsvAktarimSatirGirdi,
  CsvIceAktarYaniti,
  CsvOnizlemeYaniti,
  IslemTuru,
} from '../tipler.ts';
import { apiIndir, apiPost, apiPostForm } from './istemci.ts';

export interface CsvDisaAktarSorgu {
  baslangic?: string;
  bitis?: string;
  hesapId?: string;
  kategoriId?: string;
  tur?: IslemTuru | '';
}

export interface CsvOnizleParametreleri {
  dosya: File;
  hesapId: number;
  tarihSutunu: string;
  tutarSutunu: string;
  aciklamaSutunu: string;
  turSutunu?: string;
  kategoriSutunu?: string;
  ayirici?: string;
  varsayilanGiderKategoriId?: number;
  varsayilanGelirKategoriId?: number;
}

export async function csvDisaAktar(
  sorgu: CsvDisaAktarSorgu,
  token: string,
  signal?: AbortSignal,
): Promise<{ blob: Blob; dosyaAdi: string }> {
  const params = new URLSearchParams();
  if (sorgu.baslangic) params.set('baslangic', sorgu.baslangic);
  if (sorgu.bitis) params.set('bitis', sorgu.bitis);
  if (sorgu.hesapId) params.set('hesapId', sorgu.hesapId);
  if (sorgu.kategoriId) params.set('kategoriId', sorgu.kategoriId);
  if (sorgu.tur) params.set('tur', sorgu.tur);
  const ek = params.toString();
  return apiIndir(`/csv/disa-aktar${ek ? `?${ek}` : ''}`, { signal, token });
}

export async function csvOnizle(
  param: CsvOnizleParametreleri,
  token: string,
  signal?: AbortSignal,
): Promise<CsvOnizlemeYaniti> {
  const form = new FormData();
  form.append('dosya', param.dosya);
  form.append('hesapId', String(param.hesapId));
  form.append('tarihSutunu', param.tarihSutunu);
  form.append('tutarSutunu', param.tutarSutunu);
  form.append('aciklamaSutunu', param.aciklamaSutunu);
  if (param.turSutunu) form.append('turSutunu', param.turSutunu);
  if (param.kategoriSutunu) form.append('kategoriSutunu', param.kategoriSutunu);
  if (param.ayirici) form.append('ayirici', param.ayirici);
  if (param.varsayilanGiderKategoriId) {
    form.append(
      'varsayilanGiderKategoriId',
      String(param.varsayilanGiderKategoriId),
    );
  }
  if (param.varsayilanGelirKategoriId) {
    form.append(
      'varsayilanGelirKategoriId',
      String(param.varsayilanGelirKategoriId),
    );
  }
  return apiPostForm<CsvOnizlemeYaniti>('/csv/onizle', form, { signal, token });
}

export async function csvIceAktar(
  hesapId: number,
  satirlar: CsvAktarimSatirGirdi[],
  token: string,
): Promise<CsvIceAktarYaniti> {
  return apiPost<
    { hesapId: number; satirlar: CsvAktarimSatirGirdi[] },
    CsvIceAktarYaniti
  >('/csv/ice-aktar', { hesapId, satirlar }, { token });
}
