import type {
  TekrarlayanAtlaYaniti,
  TekrarlayanFormGirdi,
  TekrarlayanIslem,
  TekrarlayanOnayYaniti,
  VadesiGelenTekrarlayan,
} from '../tipler.ts';
import { apiDelete, apiGet, apiPatch, apiPost, apiPut } from './istemci.ts';

export async function tekrarlayanlariGetir(
  token: string,
  durum: 'tumu' | 'aktif' | 'pasif' = 'tumu',
  signal?: AbortSignal,
): Promise<TekrarlayanIslem[]> {
  return apiGet<TekrarlayanIslem[]>(
    `/tekrarlayan-islemler?durum=${durum}`,
    { signal, token },
  );
}

export async function vadesiGelenleriGetir(
  token: string,
  signal?: AbortSignal,
): Promise<VadesiGelenTekrarlayan[]> {
  return apiGet<VadesiGelenTekrarlayan[]>(
    '/tekrarlayan-islemler/vadesi-gelenler',
    { signal, token },
  );
}

export async function tekrarlayanOlustur(
  veri: TekrarlayanFormGirdi & { baslangicTarihi: string },
  token: string,
): Promise<TekrarlayanIslem> {
  return apiPost<
    TekrarlayanFormGirdi & { baslangicTarihi: string },
    TekrarlayanIslem
  >('/tekrarlayan-islemler', veri, { token });
}

export async function tekrarlayanGuncelle(
  sablonId: number,
  veri: TekrarlayanFormGirdi,
  token: string,
): Promise<TekrarlayanIslem> {
  return apiPut<TekrarlayanFormGirdi, TekrarlayanIslem>(
    `/tekrarlayan-islemler/${sablonId}`,
    veri,
    { token },
  );
}

export async function tekrarlayanDurumGuncelle(
  sablonId: number,
  aktifMi: boolean,
  token: string,
): Promise<TekrarlayanIslem> {
  return apiPatch<{ aktifMi: boolean }, TekrarlayanIslem>(
    `/tekrarlayan-islemler/${sablonId}/durum`,
    { aktifMi },
    { token },
  );
}

export async function tekrarlayanSil(
  sablonId: number,
  token: string,
): Promise<void> {
  await apiDelete(`/tekrarlayan-islemler/${sablonId}`, { token });
}

export async function tekrarlayanOnayla(
  sablonId: number,
  donem: string,
  token: string,
): Promise<TekrarlayanOnayYaniti> {
  return apiPost<{ donem: string }, TekrarlayanOnayYaniti>(
    `/tekrarlayan-islemler/${sablonId}/onayla`,
    { donem },
    { token },
  );
}

export async function tekrarlayanAtla(
  sablonId: number,
  donem: string,
  token: string,
): Promise<TekrarlayanAtlaYaniti> {
  return apiPost<{ donem: string }, TekrarlayanAtlaYaniti>(
    `/tekrarlayan-islemler/${sablonId}/atla`,
    { donem },
    { token },
  );
}
