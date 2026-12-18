import { apiGet, apiPost, apiPut } from './istemci.ts';
import type {
  KrediEkstre,
  KrediEkstreDetay,
  KrediEkstreGuncelleGirdi,
  KrediEkstreOlusturGirdi,
  KrediFaizDevirYaniti,
  KrediOdemeGirdi,
  KrediOdemeYaniti,
} from '../tipler.ts';

export async function krediEkstreleriniGetir(
  token: string,
  krediHesapId?: number,
  signal?: AbortSignal,
): Promise<KrediEkstre[]> {
  const yol = krediHesapId
    ? `/kredi-ekstreleri?kredi_hesap_id=${krediHesapId}`
    : '/kredi-ekstreleri';
  return apiGet<KrediEkstre[]>(yol, { token, signal });
}

export async function krediEkstresiDetayGetir(
  ekstreId: number,
  token: string,
  signal?: AbortSignal,
): Promise<KrediEkstreDetay> {
  return apiGet<KrediEkstreDetay>(`/kredi-ekstreleri/${ekstreId}`, {
    token,
    signal,
  });
}

export async function krediEkstresiOlustur(
  veri: KrediEkstreOlusturGirdi,
  token: string,
): Promise<KrediEkstre> {
  return apiPost<KrediEkstreOlusturGirdi, KrediEkstre>(
    '/kredi-ekstreleri',
    veri,
    { token },
  );
}

export async function krediEkstresiGuncelle(
  ekstreId: number,
  veri: KrediEkstreGuncelleGirdi,
  token: string,
): Promise<KrediEkstre> {
  return apiPut<KrediEkstreGuncelleGirdi, KrediEkstre>(
    `/kredi-ekstreleri/${ekstreId}`,
    veri,
    { token },
  );
}

export async function krediEkstresiOde(
  ekstreId: number,
  veri: KrediOdemeGirdi,
  token: string,
): Promise<KrediOdemeYaniti> {
  return apiPost<KrediOdemeGirdi, KrediOdemeYaniti>(
    `/kredi-ekstreleri/${ekstreId}/odeme`,
    veri,
    { token },
  );
}

export async function krediEkstresiFaizUygula(
  ekstreId: number,
  token: string,
): Promise<KrediFaizDevirYaniti> {
  return apiPost<Record<string, never>, KrediFaizDevirYaniti>(
    `/kredi-ekstreleri/${ekstreId}/faiz-uygula`,
    {},
    { token },
  );
}
