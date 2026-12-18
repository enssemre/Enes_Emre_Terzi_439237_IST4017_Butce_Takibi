import { apiDelete, apiGet, apiPost, apiPut } from './istemci.ts';
import type {
  Kategori,
  KategoriBagliKayitOzeti,
  KategoriGirdi,
  KategoriTuru,
} from '../tipler.ts';

export type KategoriDurumu = 'aktif' | 'arsiv' | 'tumu';

export async function kategorileriGetir(
  token: string,
  durum: KategoriDurumu = 'aktif',
  tur?: KategoriTuru,
  signal?: AbortSignal,
): Promise<Kategori[]> {
  const parametre = new URLSearchParams({ durum });
  if (tur) parametre.set('tur', tur);
  return apiGet<Kategori[]>(`/kategoriler?${parametre.toString()}`, {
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

export async function kategoriArsivle(
  kategoriId: number,
  token: string,
): Promise<Kategori> {
  return apiDelete<Kategori>(`/kategoriler/${kategoriId}`, { token });
}

export async function kategoriGeriYukle(
  kategoriId: number,
  token: string,
): Promise<Kategori> {
  return apiPost<Record<string, never>, Kategori>(
    `/kategoriler/${kategoriId}/geri-yukle`,
    {},
    { token },
  );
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
