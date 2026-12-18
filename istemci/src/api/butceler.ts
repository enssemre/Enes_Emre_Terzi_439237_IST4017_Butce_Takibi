import { apiDelete, apiGet, apiPost, apiPut } from './istemci.ts';
import type {
  AylikKategoriRaporu,
  Butce,
  ButceGuncelleGirdi,
  ButceOlusturGirdi,
  GenelBakis,
} from '../tipler.ts';

export async function butceleriGetir(
  ay: string,
  token: string,
  signal?: AbortSignal,
): Promise<Butce[]> {
  const parametre = new URLSearchParams({ ay });
  return apiGet<Butce[]>(`/butceler?${parametre.toString()}`, {
    token,
    signal,
  });
}

export async function butceOlustur(
  veri: ButceOlusturGirdi,
  token: string,
): Promise<Butce> {
  return apiPost<ButceOlusturGirdi, Butce>('/butceler', veri, { token });
}

export async function butceGuncelle(
  butceId: number,
  veri: ButceGuncelleGirdi,
  token: string,
): Promise<Butce> {
  return apiPut<ButceGuncelleGirdi, Butce>(`/butceler/${butceId}`, veri, {
    token,
  });
}

export async function butceSil(butceId: number, token: string): Promise<void> {
  await apiDelete(`/butceler/${butceId}`, { token });
}

export async function aylikKategoriRaporuGetir(
  ay: string,
  token: string,
  signal?: AbortSignal,
): Promise<AylikKategoriRaporu> {
  const parametre = new URLSearchParams({ ay });
  return apiGet<AylikKategoriRaporu>(
    `/raporlar/aylik-kategoriler?${parametre.toString()}`,
    { token, signal },
  );
}

export async function genelBakisGetir(
  ay: string,
  token: string,
  signal?: AbortSignal,
): Promise<GenelBakis> {
  const parametre = new URLSearchParams({ ay });
  return apiGet<GenelBakis>(
    `/raporlar/genel-bakis?${parametre.toString()}`,
    { token, signal },
  );
}
