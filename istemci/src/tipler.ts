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
}

export interface IlkHesapCikti {
  readonly id: number;
  ad: string;
  tur: HesapTuru;
  acilisKurus: number;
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
  islemSayisi: number;
  olusturmaZamani: string;
}

export interface HesapOlusturGirdi {
  ad: string;
  tur: HesapTuru;
  acilisKurus: number;
}

export interface HesapGuncelleGirdi {
  ad: string;
  acilisKurus: number;
}

export interface HesapOzeti {
  nakitBankaToplamKurus: number;
  krediToplamKurus: number;
  netBakiyeKurus: number;
  hesapSayisi: number;
}

export interface HesapIslemGecmisi {
  readonly id: number;
  readonly hesapId: number | null;
  hesapAdi?: string | null;
  readonly karsiHesapId: number | null;
  readonly kategoriId: number | null;
  kategoriAdi?: string | null;
  kategoriSilindiMi?: boolean;
  tur: IslemCiktiTuru;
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

export interface Kategori {
  readonly id: number;
  ad: string;
  tur: KategoriTuru;
  varsayilanMi: boolean;
  olusturmaZamani: string;
}

export interface KategoriGirdi {
  ad: string;
  tur: KategoriTuru;
}

export interface KategoriBagliButceOzeti {
  readonly id: number;
  ay: string;
  sinirKurus: number;
}

export interface KategoriBagliTekrarlayanOzeti {
  readonly id: number;
  hesapId: number | null;
  tutarKurus: number;
  aciklama: string;
  sonrakiTarih: string;
  aktifMi: boolean;
}

export interface KategoriBagliKayitOzeti {
  kategori: Kategori;
  islemSayisi: number;
  butceler: KategoriBagliButceOzeti[];
  tekrarlayanlar: KategoriBagliTekrarlayanOzeti[];
}

export type IslemTuru = 'gelir' | 'gider';
export type IslemCiktiTuru = 'gelir' | 'gider' | 'kredi_odemesi';

export interface Islem {
  readonly id: number;
  readonly hesapId: number | null;
  hesapAdi: string;
  readonly karsiHesapId: number | null;
  readonly kategoriId: number | null;
  kategoriAdi: string;
  kategoriSilindiMi: boolean;
  tur: IslemCiktiTuru;
  kaynak: string;
  tutarKurus: number;
  tarih: string;
  aciklama: string;
  olusturmaZamani: string;
}

export interface IslemGirdi {
  hesapId: number;
  kategoriId: number;
  tutarKurus: number;
  tarih: string;
  aciklama: string;
}

export interface IslemSayfaYaniti {
  kayitlar: Islem[];
  toplam: number;
}

export interface Butce {
  readonly id: number;
  readonly kategoriId: number;
  kategoriAdi: string;
  ay: string;
  sinirKurus: number;
  harcananKurus: number;
  kalanKurus: number;
  yuzde: number;
  olusturmaZamani: string;
}

export interface ButceOlusturGirdi {
  kategoriId: number;
  ay: string;
  sinirKurus: number;
}

export interface ButceGuncelleGirdi {
  sinirKurus: number;
}

export interface KategoriAylikToplam {
  kategoriId: number | null;
  kategoriAdi: string;
  kategoriSilindiMi: boolean;
  tur: IslemTuru;
  toplamKurus: number;
}

export interface AylikKategoriRaporu {
  ay: string;
  toplamGelirKurus: number;
  toplamGiderKurus: number;
  netKurus: number;
  kategoriler: KategoriAylikToplam[];
}

export interface GenelBakis {
  ay: string;
  aylikRapor: AylikKategoriRaporu;
  hesapOzeti: HesapOzeti;
  hesaplar: Hesap[];
  butceler: Butce[];
  sonIslemler: Islem[];
}

export type CsvSatirDurumu = 'aktarilabilir' | 'supheli_tekrar' | 'hatali';

export interface CsvOnizlemeSatiri {
  satirNo: number;
  durum: CsvSatirDurumu;
  secilebilirMi: boolean;
  nedenler: string[];
  tarih: string | null;
  tur: KategoriTuru | null;
  tutarKurus: number | null;
  aciklama: string;
  kategoriId: number | null;
  kategoriAdi: string | null;
  eslesenIslemId: number | null;
  hamTarih: string;
  hamTutar: string;
  hamTur: string;
  hamKategori: string;
}

export interface CsvOnizlemeYaniti {
  hesapId: number;
  hesapAdi: string;
  hesapTuru: HesapTuru;
  ayirici: string;
  basliklar: string[];
  toplamSatir: number;
  aktarilabilirSayisi: number;
  supheliTekrarSayisi: number;
  hataliSayisi: number;
  bilgiNotu: string | null;
  satirlar: CsvOnizlemeSatiri[];
}

export interface CsvAktarimSatirGirdi {
  satirNo: number;
  tarih: string;
  tur: KategoriTuru;
  tutarKurus: number;
  kategoriId: number;
  aciklama: string;
}

export interface CsvIceAktarYaniti {
  eklenenAdet: number;
  islemler: Islem[];
  mesaj: string;
}

export type TekrarSiklik = 'aylik';

export interface TekrarlayanIslem {
  readonly id: number;
  hesapId: number | null;
  hesapAdi: string;
  hesapTuru: HesapTuru | null;
  kategoriId: number;
  kategoriAdi: string;
  kategoriTuru: KategoriTuru;
  tutarKurus: number;
  aciklama: string;
  siklik: TekrarSiklik;
  baslangicTarihi: string;
  sonrakiTarih: string;
  sonrakiDonem: string;
  aktifMi: boolean;
  otomatikOlustur: boolean;
  vadesiGeldiMi: boolean;
  onaylanabilirMi: boolean;
  engelNedeni: string | null;
  olusturmaZamani: string;
}

export interface VadesiGelenTekrarlayan {
  readonly sablonId: number;
  donem: string;
  vadeTarihi: string;
  hesapId: number | null;
  hesapAdi: string;
  hesapTuru: HesapTuru | null;
  kategoriId: number;
  kategoriAdi: string;
  kategoriTuru: KategoriTuru;
  tutarKurus: number;
  aciklama: string;
  gecikmisDonemSayisi: number;
  onaylanabilirMi: boolean;
  atlanabilirMi: boolean;
  engelNedeni: string | null;
}

export interface TekrarlayanFormGirdi {
  hesapId: number;
  kategoriId: number;
  tutarKurus: number;
  aciklama: string;
  baslangicTarihi?: string;
  otomatikOlustur?: boolean;
}

export interface TekrarlayanOnayYaniti {
  sablon: TekrarlayanIslem;
  islem: Islem;
  onaylananDonem: string;
  mesaj: string;
}

export interface TekrarlayanAtlaYaniti {
  sablon: TekrarlayanIslem;
  atlananDonem: string;
  mesaj: string;
}

export interface SaglikDurumu {
  durum: string;
  uygulama: string;
  surum: string;
  mesaj: string;
}
