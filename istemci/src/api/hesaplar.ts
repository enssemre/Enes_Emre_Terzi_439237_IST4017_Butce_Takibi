import { apiDelete, apiGet, apiPost, apiPut } from './istemci.ts';
import type {
  Hesap,
  HesapGuncelleGirdi,
  HesapIslemGecmisi,
  HesapOlusturGirdi,
  HesapOzeti,
  TopluArsivleGirdi,
  TopluArsivleYaniti,
} from '../tipler.ts';

export type HesapDurumu = 'aktif' | 'arsiv' | 'tumu';

export async function hesaplariGetir(
  token: string,
  durum: HesapDurumu = 'aktif',
  signal?: AbortSignal,
): Promise<Hesap[]> {
  const parametreler = new URLSearchParams({ durum });
  return apiGet<Hesap[]>(`/hesaplar?${parametreler.toString()}`, {
    token,
    signal,
  });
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

export async function hesapArsivle(
  hesapId: number,
  token: string,
): Promise<Hesap> {
  return apiDelete<Hesap>(`/hesaplar/${hesapId}`, { token });
}

export async function hesaplariTopluArsivle(
  veri: TopluArsivleGirdi,
  token: string,
): Promise<TopluArsivleYaniti> {
  return apiPost<TopluArsivleGirdi, TopluArsivleYaniti>(
    '/hesaplar/toplu-arsivle',
    veri,
    { token },
  );
}

export async function hesapGeriYukle(
  hesapId: number,
  token: string,
): Promise<Hesap> {
  return apiPost<Record<string, never>, Hesap>(
    `/hesaplar/${hesapId}/geri-yukle`,
    {},
    { token },
  );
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
