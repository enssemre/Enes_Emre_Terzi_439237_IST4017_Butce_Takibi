import { apiDelete, apiGet, apiPost, apiPut } from './istemci.ts';
import type {
  VarsayilanKategori,
  VarsayilanKategoriGirdi,
  YonetimOzeti,
} from '../tipler.ts';

export type VarsayilanKategoriDurumu = 'tumu' | 'aktif' | 'arsiv';

export async function varsayilanKategorileriGetir(
  token: string,
  durum: VarsayilanKategoriDurumu = 'tumu',
  signal?: AbortSignal,
): Promise<VarsayilanKategori[]> {
  const parametre = new URLSearchParams({ durum });
  return apiGet<VarsayilanKategori[]>(
    `/yonetim/kategoriler?${parametre.toString()}`,
    { token, signal },
  );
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

export async function varsayilanKategoriArsivle(
  kategoriId: number,
  token: string,
): Promise<VarsayilanKategori> {
  return apiDelete<VarsayilanKategori>(`/yonetim/kategoriler/${kategoriId}`, {
    token,
  });
}

export async function varsayilanKategoriGeriYukle(
  kategoriId: number,
  token: string,
): Promise<VarsayilanKategori> {
  return apiPost<Record<string, never>, VarsayilanKategori>(
    `/yonetim/kategoriler/${kategoriId}/geri-yukle`,
    {},
    { token },
  );
}

export async function yonetimOzetiniGetir(
  token: string,
  signal?: AbortSignal,
): Promise<YonetimOzeti> {
  return apiGet<YonetimOzeti>('/yonetim/ozet', { token, signal });
}
