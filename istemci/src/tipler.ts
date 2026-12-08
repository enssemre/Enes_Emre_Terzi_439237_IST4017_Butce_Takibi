export type Rol = 'kullanici' | 'yonetici';

export interface ProfilBilgisi {
  readonly id: number;
  kullaniciAdi: string;
  ad: string;
  soyad: string;
  rol: Rol;
  olusturmaZamani: string;
  guncellemeZamani: string;
  aktifHesapSayisi: number;
  ilkKurulumTamam: boolean;
}

export interface TokenYaniti {
  accessToken: string;
  tokenType: string;
}

export type HesapTuru = 'nakit' | 'banka' | 'kredi';

export interface IlkHesapGirdi {
  ad: string;
  tur: HesapTuru;
  acilisKurus: number;
  krediLimitiKurus: number | null;
}

export interface IlkHesapCikti {
  readonly id: number;
  ad: string;
  tur: HesapTuru;
  acilisKurus: number;
  krediLimitiKurus: number | null;
  olusturmaZamani: string;
}

export interface KayitGirdi {
  ad: string;
  soyad: string;
  kullaniciAdi: string;
  sifre: string;
  ilkHesap?: IlkHesapGirdi | null;
}

export interface ProfilGuncelleGirdi {
  ad: string;
  soyad: string;
  kullaniciAdi: string;
}

export interface SifreDegistirGirdi {
  mevcutSifre: string;
  yeniSifre: string;
}

export interface MesajYaniti {
  mesaj: string;
}

export interface Hesap {
  readonly id: number;
  readonly kullaniciId: number;
  ad: string;
  tur: HesapTuru;
  acilisKurus: number;
  guncelBakiyeKurus: number;
  krediLimitiKurus: number | null;
  arsivlendiMi: boolean;
}

export type KategoriTuru = 'gelir' | 'gider';

export interface VarsayilanKategori {
  readonly id: number;
  ad: string;
  tur: KategoriTuru;
  olusturmaZamani: string;
}

export interface VarsayilanKategoriGirdi {
  ad: string;
  tur: KategoriTuru;
}

export interface YonetimOzeti {
  toplamKullaniciSayisi: number;
  standartKullaniciSayisi: number;
  yoneticiSayisi: number;
  varsayilanKategoriSayisi: number;
  toplamHesapSayisi: number;
  toplamIslemSayisi: number;
}

export type IslemTuru = 'gelir' | 'gider' | 'kredi_odemesi' | 'kredi_faizi';

export interface Islem {
  readonly id: number;
  readonly kullaniciId: number;
  readonly hesapId: number;
  readonly kategoriId: number | null;
  tur: IslemTuru;
  tutarKurus: number;
  tarih: string;
  aciklama: string;
}

export interface Butce {
  readonly id: number;
  readonly kullaniciId: number;
  readonly kategoriId: number;
  ay: string;
  sinirKurus: number;
}

export interface SaglikDurumu {
  durum: string;
  uygulama: string;
  surum: string;
  mesaj: string;
}
