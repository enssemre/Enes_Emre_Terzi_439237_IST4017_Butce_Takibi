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
  ad: string;
  tur: HesapTuru;
  acilisKurus: number;
  guncelBakiyeKurus: number;
  borcKurus: number;
  eksiBakiyeMi: boolean;
  krediLimitiKurus: number | null;
  krediKullanimYuzdesi: number | null;
  arsivlendiMi: boolean;
  arsivlenmeZamani: string | null;
  kaliciSilmeZamani: string | null;
  olusturmaZamani: string;
}

export interface HesapOlusturGirdi {
  ad: string;
  tur: HesapTuru;
  acilisKurus: number;
  krediLimitiKurus: number | null;
}

export interface HesapGuncelleGirdi {
  ad: string;
  acilisKurus: number;
  krediLimitiKurus: number | null;
}

export interface HesapOzeti {
  nakitBankaToplamKurus: number;
  eksiBakiyeBorcKurus: number;
  krediBorcuKurus: number;
  netBakiyeKurus: number;
  aktifHesapSayisi: number;
  arsivliHesapSayisi: number;
}

export interface TopluArsivleGirdi {
  tur: HesapTuru | null;
}

export interface TopluArsivleYaniti {
  arsivlenenAdet: number;
  kaliciSilmeZamani: string | null;
  mesaj: string;
}

export interface HesapIslemGecmisi {
  readonly id: number;
  readonly hesapId: number;
  readonly karsiHesapId: number | null;
  readonly kategoriId: number | null;
  tur: IslemTuru;
  kaynak: string;
  tutarKurus: number;
  tarih: string;
  aciklama: string;
  olusturmaZamani: string;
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
