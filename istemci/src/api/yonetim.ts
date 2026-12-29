import { apiDelete, apiGet, apiPost, apiPut } from './istemci.ts';
import type {
  VarsayilanKategori,
  VarsayilanKategoriGirdi,
  YonetimOzeti,
} from '../tipler.ts';

export async function varsayilanKategorileriGetir(
  token: string,
  signal?: AbortSignal,
): Promise<VarsayilanKategori[]> {
  return apiGet<VarsayilanKategori[]>('/yonetim/kategoriler', {
    token,
    signal,
  });
}

export async function varsayilanKategoriEkle(
  veri: VarsayilanKategoriGirdi,
  token: string,
): Promise<VarsayilanKategori> {
  return apiPost<VarsayilanKategoriGirdi, VarsayilanKategori>(
    '/yonetim/kategoriler',
    veri,
    { token },
  );
}

export async function varsayilanKategoriGuncelle(
  kategoriId: number,
  veri: VarsayilanKategoriGirdi,
  token: string,
): Promise<VarsayilanKategori> {
  return apiPut<VarsayilanKategoriGirdi, VarsayilanKategori>(
    `/yonetim/kategoriler/${kategoriId}`,
    veri,
    { token },
  );
}

export async function varsayilanKategoriSil(
  kategoriId: number,
  token: string,
): Promise<void> {
  await apiDelete(`/yonetim/kategoriler/${kategoriId}`, { token });
}

export async function yonetimOzetiniGetir(
  token: string,
  signal?: AbortSignal,
): Promise<YonetimOzeti> {
  return apiGet<YonetimOzeti>('/yonetim/ozet', { token, signal });
}
