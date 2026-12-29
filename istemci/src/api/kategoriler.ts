import { apiDelete, apiGet, apiPost, apiPut } from './istemci.ts';
import type {
  Kategori,
  KategoriBagliKayitOzeti,
  KategoriGirdi,
  KategoriTuru,
} from '../tipler.ts';

export async function kategorileriGetir(
  token: string,
  tur?: KategoriTuru,
  signal?: AbortSignal,
): Promise<Kategori[]> {
  const parametre = new URLSearchParams();
  if (tur) parametre.set('tur', tur);
  const ek = parametre.toString();
  return apiGet<Kategori[]>(`/kategoriler${ek ? `?${ek}` : ''}`, {
    token,
    signal,
  });
}

export async function kategoriOlustur(
  veri: KategoriGirdi,
  token: string,
): Promise<Kategori> {
  return apiPost<KategoriGirdi, Kategori>('/kategoriler', veri, { token });
}

export async function kategoriGuncelle(
  kategoriId: number,
  veri: KategoriGirdi,
  token: string,
): Promise<Kategori> {
  return apiPut<KategoriGirdi, Kategori>(`/kategoriler/${kategoriId}`, veri, {
    token,
  });
}

export async function kategoriSil(
  kategoriId: number,
  token: string,
): Promise<void> {
  await apiDelete(`/kategoriler/${kategoriId}`, { token });
}

export async function kategoriBagliKayitlariGetir(
  kategoriId: number,
  token: string,
  signal?: AbortSignal,
): Promise<KategoriBagliKayitOzeti> {
  return apiGet<KategoriBagliKayitOzeti>(
    `/kategoriler/${kategoriId}/bagli-kayitlar`,
    { token, signal },
  );
}
