import {
  createContext,
  useCallback,
  useEffect,
  useState,
  type ReactNode,
} from 'react';
import { girisYap as girisYapApi, kayitOl as kayitOlApi } from '../api/auth.ts';
import { profiliGetir } from '../api/profil.ts';
import type { KayitGirdi, ProfilBilgisi } from '../tipler.ts';
import {
  oturumuKaydet,
  oturumuTemizle,
  yenilemedeOturumuYukle,
} from '../yardimcilar/oturumDeposu.ts';

export interface OturumBaglami {
  kullanici: ProfilBilgisi | null;
  token: string | null;
  yukleniyor: boolean;
  girisYap: (kullaniciAdi: string, sifre: string) => Promise<ProfilBilgisi>;
  kayitOl: (veri: KayitGirdi) => Promise<ProfilBilgisi>;
  cikisYap: () => void;
  profiliYenile: () => Promise<ProfilBilgisi | null>;
  kullaniciyiGuncelle: (guncel: ProfilBilgisi) => void;
}

export const OturumContext = createContext<OturumBaglami | null>(null);

export function OturumProvider({ children }: { children: ReactNode }) {
  const [kullanici, setKullanici] = useState<ProfilBilgisi | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [yukleniyor, setYukleniyor] = useState(true);

  useEffect(() => {
    let aktif = true;
    yenilemedeOturumuYukle(window.localStorage, (mevcutToken) =>
      profiliGetir(mevcutToken),
    )
      .then((durum) => {
        if (!aktif) return;
        setToken(durum.token);
        setKullanici(durum.kullanici);
      })
      .finally(() => {
        if (aktif) {
          setYukleniyor(false);
        }
      });

    return () => {
      aktif = false;
    };
  }, []);

  const oturumStateKaydet = useCallback(
    (yeniToken: string, yeniKullanici: ProfilBilgisi) => {
      setToken(yeniToken);
      setKullanici(yeniKullanici);
      oturumuKaydet(window.localStorage, yeniToken, yeniKullanici);
    },
    [],
  );

  const cikisYap = useCallback(() => {
    setToken(null);
    setKullanici(null);
    oturumuTemizle(window.localStorage);
  }, []);

  const girisYap = useCallback(
    async (kullaniciAdi: string, sifre: string): Promise<ProfilBilgisi> => {
      const tokenYaniti = await girisYapApi(kullaniciAdi, sifre);
      const profil = await profiliGetir(tokenYaniti.accessToken);
      oturumStateKaydet(tokenYaniti.accessToken, profil);
      return profil;
    },
    [oturumStateKaydet],
  );

  const kayitOl = useCallback(
    async (veri: KayitGirdi): Promise<ProfilBilgisi> => {
      await kayitOlApi(veri);
      const tokenYaniti = await girisYapApi(veri.kullaniciAdi, veri.sifre);
      const profil = await profiliGetir(tokenYaniti.accessToken);
      oturumStateKaydet(tokenYaniti.accessToken, profil);
      return profil;
    },
    [oturumStateKaydet],
  );

  const profiliYenile = useCallback(async (): Promise<ProfilBilgisi | null> => {
    if (!token) return null;
    const guncel = await profiliGetir(token);
    oturumStateKaydet(token, guncel);
    return guncel;
  }, [oturumStateKaydet, token]);

  const kullaniciyiGuncelle = useCallback(
    (guncel: ProfilBilgisi) => {
      if (!token) return;
      oturumStateKaydet(token, guncel);
    },
    [oturumStateKaydet, token],
  );

  return (
    <OturumContext.Provider
      value={{
        kullanici,
        token,
        yukleniyor,
        girisYap,
        kayitOl,
        cikisYap,
        profiliYenile,
        kullaniciyiGuncelle,
      }}
    >
      {children}
    </OturumContext.Provider>
  );
}
