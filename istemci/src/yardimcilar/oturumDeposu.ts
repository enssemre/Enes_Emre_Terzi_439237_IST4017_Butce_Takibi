import type { ProfilBilgisi } from '../tipler.ts';

export const TOKEN_ANAHTARI = 'butce-oturum-token';
export const KULLANICI_ANAHTARI = 'butce-oturum-kullanici';

export interface DepoArayuzu {
  getItem(anahtar: string): string | null;
  setItem(anahtar: string, deger: string): void;
  removeItem(anahtar: string): void;
}

export interface OturumDurumu {
  token: string | null;
  kullanici: ProfilBilgisi | null;
}

export function oturumuKaydet(
  depo: DepoArayuzu,
  token: string,
  kullanici: ProfilBilgisi,
): void {
  depo.setItem(TOKEN_ANAHTARI, token);
  depo.setItem(KULLANICI_ANAHTARI, JSON.stringify(kullanici));
}

export function oturumuTemizle(depo: DepoArayuzu): void {
  depo.removeItem(TOKEN_ANAHTARI);
  depo.removeItem(KULLANICI_ANAHTARI);
}

export function kayitliOturumuOku(depo: DepoArayuzu): OturumDurumu {
  const token = depo.getItem(TOKEN_ANAHTARI);
  const hamKullanici = depo.getItem(KULLANICI_ANAHTARI);
  if (!token) {
    return { token: null, kullanici: null };
  }
  if (!hamKullanici) {
    return { token, kullanici: null };
  }
  try {
    return { token, kullanici: JSON.parse(hamKullanici) as ProfilBilgisi };
  } catch {
    oturumuTemizle(depo);
    return { token: null, kullanici: null };
  }
}

/**
 * Sayfa yenilendiğinde localStorage içindeki token'ı sunucudan doğrular.
 * Geçerli token varsa güncel profil verisiyle oturum korunur; 401 dönerse
 * oturum temizlenir.
 */
export async function yenilemedeOturumuYukle(
  depo: DepoArayuzu,
  profilGetirici: (token: string) => Promise<ProfilBilgisi>,
): Promise<OturumDurumu> {
  const kayitli = kayitliOturumuOku(depo);
  if (!kayitli.token) {
    return { token: null, kullanici: null };
  }

  try {
    const guncelProfil = await profilGetirici(kayitli.token);
    oturumuKaydet(depo, kayitli.token, guncelProfil);
    return { token: kayitli.token, kullanici: guncelProfil };
  } catch (err: unknown) {
    const durum =
      typeof err === 'object' && err !== null && 'status' in err
        ? (err as { status?: unknown }).status
        : undefined;
    if (durum === 401 || !kayitli.kullanici) {
      oturumuTemizle(depo);
      return { token: null, kullanici: null };
    }
    return kayitli;
  }
}
