import { apiDelete, apiGet, apiPatch, apiPost } from './istemci.ts';
import type {
  IlkHesapCikti,
  IlkHesapGirdi,
  MesajYaniti,
  ProfilBilgisi,
  ProfilGuncelleGirdi,
  SifreDegistirGirdi,
} from '../tipler.ts';

export async function profiliGetir(
  token: string,
  signal?: AbortSignal,
): Promise<ProfilBilgisi> {
  return apiGet<ProfilBilgisi>('/profil', { token, signal });
}

export async function profiliGuncelle(
  veri: ProfilGuncelleGirdi,
  token: string,
): Promise<ProfilBilgisi> {
  return apiPatch<ProfilGuncelleGirdi, ProfilBilgisi>('/profil', veri, { token });
}

export async function sifreyiDegistir(
  veri: SifreDegistirGirdi,
  token: string,
): Promise<MesajYaniti> {
  return apiPatch<SifreDegistirGirdi, MesajYaniti>('/profil/sifre', veri, {
    token,
  });
}

export async function ilkHesapOlustur(
  veri: IlkHesapGirdi,
  token: string,
): Promise<IlkHesapCikti> {
  return apiPost<IlkHesapGirdi, IlkHesapCikti>('/profil/ilk-hesap', veri, {
    token,
  });
}

export async function profiliSil(token: string): Promise<void> {
  await apiDelete('/profil', { token });
}
