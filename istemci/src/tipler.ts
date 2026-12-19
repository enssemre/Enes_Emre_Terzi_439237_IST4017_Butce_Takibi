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
  readonly hesapId: number | null;
  hesapAdi?: string | null;
  readonly karsiHesapId: number | null;
  readonly kategoriId: number | null;
  kategoriAdi?: string | null;
  kategoriSilindiMi?: boolean;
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
  arsivlendiMi: boolean;
  arsivlenmeZamani: string | null;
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
  arsivlendiMi: boolean;
  arsivlenmeZamani: string | null;
  kaliciSilmeZamani: string | null;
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
  hesapId: number;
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

export type IslemTuru = 'gelir' | 'gider' | 'kredi_odemesi' | 'kredi_faizi';

export interface Islem {
  readonly id: number;
  readonly hesapId: number | null;
  hesapAdi: string;
  readonly karsiHesapId: number | null;
  readonly kategoriId: number | null;
  kategoriAdi: string;
  kategoriSilindiMi: boolean;
  kategoriArsivliMi: boolean;
  tur: IslemTuru;
  kaynak: string;
  tutarKurus: number;
  tarih: string;
  aciklama: string;
  eksiBakiyeUyari: boolean;
  asgariAltiUyari?: boolean;
  krediEkstreId?: number | null;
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
  kategoriArsivliMi: boolean;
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
  kategoriArsivliMi: boolean;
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

export type OdemeTipi = 'asgari' | 'tam' | 'ozel';

export interface KrediEkstre {
  readonly id: number;
  readonly krediHesapId: number;
  krediHesapAdi: string;
  donem: string;
  ekstreBorcuKurus: number;
  asgariOdemeKurus: number;
  sonOdemeTarihi: string;
  aylikFaizOraniBp: number;
  odenenKurus: number;
  kalanEkstreBorcuKurus: number;
  kalanAsgariOdemeKurus: number;
  devredenBorcKurus: number;
  uygulananFaizKurus: number;
  faizUygulandiMi: boolean;
  guncelKartBorcuKurus: number;
  krediLimitiKurus: number | null;
  krediKullanimYuzdesi: number | null;
  asgariTamamlandiMi: boolean;
  tamamenOdendiMi: boolean;
  asgariAltiUyari: boolean;
  olusturmaZamani: string;
}

export interface KrediEkstreDetay {
  ekstre: KrediEkstre;
  hareketler: Islem[];
}

export interface KrediEkstreOlusturGirdi {
  krediHesapId: number;
  donem: string;
  ekstreBorcuKurus: number;
  asgariOdemeKurus: number;
  sonOdemeTarihi: string;
  aylikFaizOraniBp: number;
}

export interface KrediEkstreGuncelleGirdi {
  ekstreBorcuKurus: number;
  asgariOdemeKurus: number;
  sonOdemeTarihi: string;
  aylikFaizOraniBp: number;
}

export interface KrediOdemeGirdi {
  odemeHesapId: number;
  odemeTipi: OdemeTipi;
  tutarKurus?: number | null;
  tarih: string;
  aciklama: string;
}

export interface KrediOdemeYaniti {
  ekstre: KrediEkstre;
  islem: Islem;
  odenenTutarKurus: number;
  asgariAltiUyari: boolean;
  uyariMesaji: string | null;
  odemeHesapGuncelBakiyeKurus: number;
  krediKartGuncelBorcKurus: number;
}

export interface KrediFaizDevirYaniti {
  ekstre: KrediEkstre;
  faizIslemi: Islem | null;
  uygulananFaizKurus: number;
  devredenBorcKurus: number;
  mesaj: string;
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
  hesapArsivliMi: boolean;
  kategoriId: number;
  kategoriAdi: string;
  kategoriTuru: KategoriTuru;
  kategoriArsivliMi: boolean;
  tutarKurus: number;
  aciklama: string;
  siklik: TekrarSiklik;
  baslangicTarihi: string;
  sonrakiTarih: string;
  sonrakiDonem: string;
  aktifMi: boolean;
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
  hesapArsivliMi: boolean;
  kategoriId: number;
  kategoriAdi: string;
  kategoriTuru: KategoriTuru;
  kategoriArsivliMi: boolean;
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
