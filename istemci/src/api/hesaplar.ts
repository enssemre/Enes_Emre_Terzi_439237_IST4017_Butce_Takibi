import { apiDelete, apiGet, apiPost, apiPut } from './istemci.ts';
import type {
  Hesap,
  HesapGuncelleGirdi,
  HesapIslemGecmisi,
  HesapOlusturGirdi,
  HesapOzeti,
} from '../tipler.ts';

export async function hesaplariGetir(
  token: string,
  signal?: AbortSignal,
): Promise<Hesap[]> {
  return apiGet<Hesap[]>('/hesaplar', { token, signal });
}

export async function hesapOzetiniGetir(
  token: string,
  signal?: AbortSignal,
): Promise<HesapOzeti> {
  return apiGet<HesapOzeti>('/hesaplar/ozet', { token, signal });
}

export async function hesapOlustur(
  veri: HesapOlusturGirdi,
  token: string,
): Promise<Hesap> {
  return apiPost<HesapOlusturGirdi, Hesap>('/hesaplar', veri, { token });
}

export async function hesapGuncelle(
  hesapId: number,
  veri: HesapGuncelleGirdi,
  token: string,
): Promise<Hesap> {
  return apiPut<HesapGuncelleGirdi, Hesap>(`/hesaplar/${hesapId}`, veri, {
    token,
  });
}

export async function hesapSil(hesapId: number, token: string): Promise<void> {
  await apiDelete(`/hesaplar/${hesapId}`, { token });
}

export async function hesapGecmisIslemleriGetir(
  hesapId: number,
  token: string,
  signal?: AbortSignal,
): Promise<HesapIslemGecmisi[]> {
  return apiGet<HesapIslemGecmisi[]>(`/hesaplar/${hesapId}/islemler`, {
    token,
    signal,
  });
}
