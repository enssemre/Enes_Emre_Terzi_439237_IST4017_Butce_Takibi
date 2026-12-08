import { TABAN_URL, ApiHatasi, apiPost } from './istemci.ts';
import type { KayitGirdi, ProfilBilgisi, TokenYaniti } from '../tipler.ts';

interface HamTokenYaniti {
  access_token: string;
  token_type: string;
}

export async function kayitOl(veri: KayitGirdi): Promise<ProfilBilgisi> {
  return apiPost<KayitGirdi, ProfilBilgisi>('/auth/kayit', veri);
}

export async function girisYap(
  kullaniciAdi: string,
  sifre: string,
): Promise<TokenYaniti> {
  const form = new URLSearchParams();
  form.set('username', kullaniciAdi);
  form.set('password', sifre);

  const response = await fetch(`${TABAN_URL}/auth/token`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: form.toString(),
  });

  if (!response.ok) {
    const detail = await response.json().catch(() => null);
    if (response.status === 429) {
      const bekle = response.headers.get('Retry-After');
      throw new ApiHatasi(
        429,
        detail,
        bekle
          ? `Çok fazla deneme yaptınız, ${bekle} saniye sonra tekrar deneyin`
          : 'Çok fazla deneme yaptınız, biraz sonra tekrar deneyin',
      );
    }
    const sunucuMesaji =
      typeof detail === 'object' &&
      detail !== null &&
      'detail' in detail &&
      typeof (detail as { detail?: unknown }).detail === 'string'
        ? (detail as { detail: string }).detail
        : undefined;
    throw new ApiHatasi(response.status, detail, sunucuMesaji);
  }

  const ham = (await response.json()) as HamTokenYaniti;
  return {
    accessToken: ham.access_token,
    tokenType: ham.token_type,
  };
}
