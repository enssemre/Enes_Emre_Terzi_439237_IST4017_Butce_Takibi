export const TABAN_URL = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000';

export class ApiHatasi extends Error {
  status: number;
  detail: unknown;

  constructor(status: number, detail: unknown, mesaj?: string) {
    super(mesaj ?? `API hatası: ${status}`);
    this.name = 'ApiHatasi';
    this.status = status;
    this.detail = detail;
  }
}

async function cevabiIsle<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const detail = await response.json().catch(() => null);
    if (response.status === 429) {
      const bekleSaniye = response.headers.get('Retry-After');
      const mesaj = bekleSaniye
        ? `Çok fazla deneme yaptınız, ${bekleSaniye} saniye sonra tekrar deneyin`
        : 'Çok fazla deneme yaptınız, biraz sonra tekrar deneyin';
      throw new ApiHatasi(response.status, detail, mesaj);
    }
    const sunucuMesaji =
      typeof detail === 'object' && detail !== null && 'detail' in detail
        ? typeof (detail as { detail?: unknown }).detail === 'string'
          ? (detail as { detail: string }).detail
          : undefined
        : undefined;
    throw new ApiHatasi(response.status, detail, sunucuMesaji);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export interface IstekSecenekleri {
  signal?: AbortSignal;
  token?: string | null;
}

function yetkiBasligi(token?: string | null): Record<string, string> {
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export async function apiGet<T>(
  yol: string,
  { signal, token }: IstekSecenekleri = {},
): Promise<T> {
  const response = await fetch(`${TABAN_URL}${yol}`, {
    signal,
    headers: yetkiBasligi(token),
  });
  return cevabiIsle<T>(response);
}

export async function apiPost<TIn, TOut>(
  yol: string,
  govde: TIn,
  { signal, token }: IstekSecenekleri = {},
): Promise<TOut> {
  const response = await fetch(`${TABAN_URL}${yol}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...yetkiBasligi(token) },
    body: JSON.stringify(govde),
    signal,
  });
  return cevabiIsle<TOut>(response);
}

export async function apiPut<TIn, TOut>(
  yol: string,
  govde: TIn,
  { signal, token }: IstekSecenekleri = {},
): Promise<TOut> {
  const response = await fetch(`${TABAN_URL}${yol}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json', ...yetkiBasligi(token) },
    body: JSON.stringify(govde),
    signal,
  });
  return cevabiIsle<TOut>(response);
}

export async function apiPatch<TIn, TOut>(
  yol: string,
  govde: TIn,
  { signal, token }: IstekSecenekleri = {},
): Promise<TOut> {
  const response = await fetch(`${TABAN_URL}${yol}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json', ...yetkiBasligi(token) },
    body: JSON.stringify(govde),
    signal,
  });
  return cevabiIsle<TOut>(response);
}

export async function apiDelete<TOut = void>(
  yol: string,
  { signal, token }: IstekSecenekleri = {},
): Promise<TOut> {
  const response = await fetch(`${TABAN_URL}${yol}`, {
    method: 'DELETE',
    signal,
    headers: yetkiBasligi(token),
  });
  return cevabiIsle<TOut>(response);
}

export async function apiPostForm<TOut>(
  yol: string,
  formData: FormData,
  { signal, token }: IstekSecenekleri = {},
): Promise<TOut> {
  const response = await fetch(`${TABAN_URL}${yol}`, {
    method: 'POST',
    headers: yetkiBasligi(token),
    body: formData,
    signal,
  });
  return cevabiIsle<TOut>(response);
}

export async function apiIndir(
  yol: string,
  { signal, token }: IstekSecenekleri = {},
): Promise<{ blob: Blob; dosyaAdi: string }> {
  const response = await fetch(`${TABAN_URL}${yol}`, {
    signal,
    headers: yetkiBasligi(token),
  });
  if (!response.ok) {
    const detail = await response.json().catch(() => null);
    const sunucuMesaji =
      typeof detail === 'object' && detail !== null && 'detail' in detail
        ? typeof (detail as { detail?: unknown }).detail === 'string'
          ? (detail as { detail: string }).detail
          : undefined
        : undefined;
    throw new ApiHatasi(response.status, detail, sunucuMesaji);
  }
  const disposition = response.headers.get('Content-Disposition') ?? '';
  const eslesme = /filename="?([^"]+)"?/i.exec(disposition);
  const dosyaAdi = eslesme?.[1] ?? 'islemler.csv';
  const blob = await response.blob();
  return { blob, dosyaAdi };
}
