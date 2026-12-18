import { ApiHatasi, TABAN_URL, apiDelete, apiGet, apiPost, apiPut } from './istemci.ts';
import type { Islem, IslemGirdi, IslemSayfaYaniti, IslemTuru } from '../tipler.ts';

export interface IslemSorgu {
  baslangic?: string;
  bitis?: string;
  hesapId?: string;
  kategoriId?: string;
  tur?: IslemTuru | '';
  sayfa?: number;
  boyut?: number;
}

export async function islemleriGetir(
  sorgu: IslemSorgu,
  token: string,
  signal?: AbortSignal,
): Promise<IslemSayfaYaniti> {
  const parametre = new URLSearchParams();
  if (sorgu.baslangic) parametre.set('baslangic', sorgu.baslangic);
  if (sorgu.bitis) parametre.set('bitis', sorgu.bitis);
  if (sorgu.hesapId) parametre.set('hesapId', sorgu.hesapId);
  if (sorgu.kategoriId) parametre.set('kategoriId', sorgu.kategoriId);
  if (sorgu.tur) parametre.set('tur', sorgu.tur);
  parametre.set('sayfa', String(sorgu.sayfa ?? 1));
  parametre.set('boyut', String(sorgu.boyut ?? 20));

  const response = await fetch(`${TABAN_URL}/islemler?${parametre.toString()}`, {
    signal,
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) {
    const detail = await response.json().catch(() => null);
    const mesaj =
      typeof detail === 'object' &&
      detail !== null &&
      'detail' in detail &&
      typeof (detail as { detail?: unknown }).detail === 'string'
        ? (detail as { detail: string }).detail
        : undefined;
    throw new ApiHatasi(response.status, detail, mesaj);
  }
  const kayitlar = (await response.json()) as Islem[];
  const toplamBaslik = response.headers.get('X-Toplam-Kayit');
  const toplam = toplamBaslik !== null ? Number(toplamBaslik) : kayitlar.length;
  return { kayitlar, toplam };
}

export async function islemGetir(
  islemId: number,
  token: string,
  signal?: AbortSignal,
): Promise<Islem> {
  return apiGet<Islem>(`/islemler/${islemId}`, { token, signal });
}

export async function islemOlustur(
  veri: IslemGirdi,
  token: string,
): Promise<Islem> {
  return apiPost<IslemGirdi, Islem>('/islemler', veri, { token });
}

export async function islemGuncelle(
  islemId: number,
  veri: IslemGirdi,
  token: string,
): Promise<Islem> {
  return apiPut<IslemGirdi, Islem>(`/islemler/${islemId}`, veri, { token });
}

export async function islemSil(islemId: number, token: string): Promise<void> {
  await apiDelete(`/islemler/${islemId}`, { token });
}
