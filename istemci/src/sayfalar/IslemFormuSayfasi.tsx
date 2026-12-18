import { useEffect, useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router';
import { hesaplariGetir } from '../api/hesaplar.ts';
import { islemGetir, islemGuncelle, islemOlustur } from '../api/islemler.ts';
import { ApiHatasi } from '../api/istemci.ts';
import { kategorileriGetir } from '../api/kategoriler.ts';
import { HataMesaji } from '../bilesenler/HataMesaji.tsx';
import { IslemFormu } from '../bilesenler/IslemFormu.tsx';
import { Yukleniyor } from '../bilesenler/Yukleniyor.tsx';
import { useOturum } from '../hooks/useOturum.ts';
import type { Hesap, Islem, IslemGirdi, Kategori, KategoriTuru } from '../tipler.ts';

export function IslemFormuSayfasi() {
  const { id } = useParams();
  const [aramaParametreleri] = useSearchParams();
  const duzenlemeMi = Boolean(id);
  const turParametresi = aramaParametreleri.get('tur');
  const varsayilanTur: KategoriTuru | null =
    turParametresi === 'gelir' || turParametresi === 'gider'
      ? turParametresi
      : null;
  const { token } = useOturum();
  const yonlendir = useNavigate();

  const [hesaplar, setHesaplar] = useState<Hesap[]>([]);
  const [kategoriler, setKategoriler] = useState<Kategori[]>([]);
  const [mevcutIslem, setMevcutIslem] = useState<Islem | null>(null);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [gonderiliyor, setGonderiliyor] = useState(false);
  const [hata, setHata] = useState<string | null>(null);

  useEffect(() => {
    if (!token) return;
    const denetleyici = new AbortController();
    setYukleniyor(true);

    const istekler: Promise<unknown>[] = [
      hesaplariGetir(token, 'aktif', denetleyici.signal),
      kategorileriGetir(token, 'aktif', undefined, denetleyici.signal),
    ];
    if (id) {
      istekler.push(islemGetir(Number(id), token, denetleyici.signal));
    }

    Promise.all(istekler)
      .then(([hesapVeri, kategoriVeri, islemVeri]) => {
        setHesaplar(hesapVeri as Hesap[]);
        setKategoriler(kategoriVeri as Kategori[]);
        setMevcutIslem((islemVeri as Islem | undefined) ?? null);
        setHata(null);
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setHata(err instanceof ApiHatasi ? err.message : 'Form verisi yüklenemedi.');
      })
      .finally(() => setYukleniyor(false));

    return () => denetleyici.abort();
  }, [id, token]);

  async function kaydetIslem(veri: IslemGirdi) {
    if (!token) return;
    setHata(null);
    setGonderiliyor(true);
    try {
      if (duzenlemeMi && id) {
        await islemGuncelle(Number(id), veri, token);
      } else {
        await islemOlustur(veri, token);
      }
      yonlendir('/islemler');
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi ? err.message : 'İşlem kaydedilemedi.',
      );
    } finally {
      setGonderiliyor(false);
    }
  }

  if (yukleniyor) {
    return <Yukleniyor mesaj="İşlem formu hazırlanıyor…" />;
  }

  return (
    <section className="kart dar-kart">
      <h1>{duzenlemeMi ? 'İşlemi Düzenle' : 'Yeni İşlem Ekle'}</h1>
      <HataMesaji mesaj={hata} />
      <IslemFormu
        mevcutIslem={mevcutIslem}
        varsayilanTur={varsayilanTur}
        hesaplar={hesaplar}
        kategoriler={kategoriler}
        gonderiliyor={gonderiliyor}
        onKaydet={kaydetIslem}
        onIptal={() => yonlendir('/islemler')}
      />
    </section>
  );
}
