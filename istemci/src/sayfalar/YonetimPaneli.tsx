import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { ApiHatasi } from '../api/istemci.ts';
import {
  varsayilanKategoriEkle,
  varsayilanKategoriGuncelle,
  varsayilanKategorileriGetir,
  varsayilanKategoriSil,
  yonetimOzetiniGetir,
} from '../api/yonetim.ts';
import { HataMesaji } from '../bilesenler/HataMesaji.tsx';
import { Yukleniyor } from '../bilesenler/Yukleniyor.tsx';
import { useOturum } from '../hooks/useOturum.ts';
import type {
  KategoriTuru,
  VarsayilanKategori,
  YonetimOzeti,
} from '../tipler.ts';

export function YonetimPaneli() {
  const { token } = useOturum();

  const [ozet, setOzet] = useState<YonetimOzeti | null>(null);
  const [kategoriler, setKategoriler] = useState<VarsayilanKategori[]>([]);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [hata, setHata] = useState<string | null>(null);

  const [yeniAd, setYeniAd] = useState('');
  const [yeniTur, setYeniTur] = useState<KategoriTuru>('gider');
  const [duzenlenenId, setDuzenlenenId] = useState<number | null>(null);
  const [islemSuruyor, setIslemSuruyor] = useState(false);

  const verileriYukle = useCallback(
    async (signal?: AbortSignal) => {
      if (!token) return;
      setYukleniyor(true);
      try {
        const [ozetVeri, kategoriListesi] = await Promise.all([
          yonetimOzetiniGetir(token, signal),
          varsayilanKategorileriGetir(token, signal),
        ]);
        setOzet(ozetVeri);
        setKategoriler(kategoriListesi);
        setHata(null);
      } catch (err: unknown) {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setHata(
          err instanceof ApiHatasi
            ? err.message
            : 'Yönetim verileri yüklenemedi.',
        );
      } finally {
        setYukleniyor(false);
      }
    },
    [token],
  );

  useEffect(() => {
    const denetleyici = new AbortController();
    void verileriYukle(denetleyici.signal);
    return () => denetleyici.abort();
  }, [verileriYukle]);

  async function kategoriFormGonder(e: FormEvent) {
    e.preventDefault();
    if (!token) return;
    setHata(null);
    setIslemSuruyor(true);
    try {
      if (duzenlenenId !== null) {
        await varsayilanKategoriGuncelle(
          duzenlenenId,
          { ad: yeniAd.trim(), tur: yeniTur },
          token,
        );
      } else {
        await varsayilanKategoriEkle(
          { ad: yeniAd.trim(), tur: yeniTur },
          token,
        );
      }
      setYeniAd('');
      setYeniTur('gider');
      setDuzenlenenId(null);
      await verileriYukle();
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi ? err.message : 'Kategori kaydedilemedi.',
      );
    } finally {
      setIslemSuruyor(false);
    }
  }

  async function kategoriSilIslem(kategoriId: number) {
    if (!token) return;
    setHata(null);
    try {
      await varsayilanKategoriSil(kategoriId, token);
      await verileriYukle();
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi ? err.message : 'Kategori silinemedi.',
      );
    }
  }

  function duzenlemeyeAl(kategori: VarsayilanKategori) {
    setDuzenlenenId(kategori.id);
    setYeniAd(kategori.ad);
    setYeniTur(kategori.tur);
  }

  if (yukleniyor) {
    return <Yukleniyor mesaj="Yönetim paneli yükleniyor…" />;
  }

  return (
    <div className="sayfa-izgarasi">
      <section className="kart">
        <h1>Yönetim Paneli (Anonim Özet)</h1>
        <p className="bilgi">
          Gizlilik kuralı gereği yönetici yalnızca sistem geneli anonim sayıları
          ve varsayılan kategorileri görür; kişisel hesap, işlem veya bakiye
          ayrıntıları görüntülenmez.
        </p>
        <HataMesaji mesaj={hata} />
        {ozet && (
          <dl className="durum-listesi">
            <div>
              <dt>Toplam Kullanıcı</dt>
              <dd>{ozet.toplamKullaniciSayisi}</dd>
            </div>
            <div>
              <dt>Standart Kullanıcı</dt>
              <dd>{ozet.standartKullaniciSayisi}</dd>
            </div>
            <div>
              <dt>Varsayılan Kategori</dt>
              <dd>{ozet.varsayilanKategoriSayisi}</dd>
            </div>
            <div>
              <dt>Toplam Finans Hesabı</dt>
              <dd>{ozet.toplamHesapSayisi}</dd>
            </div>
            <div>
              <dt>Toplam İşlem Adedi</dt>
              <dd>{ozet.toplamIslemSayisi}</dd>
            </div>
          </dl>
        )}
      </section>

      <section className="kart">
        <h2>
          {duzenlenenId !== null
            ? 'Varsayılan Kategoriyi Düzenle'
            : 'Yeni Varsayılan Kategori Ekle'}
        </h2>
        <form className="form-satiri" onSubmit={kategoriFormGonder}>
          <input
            type="text"
            value={yeniAd}
            onChange={(e) => setYeniAd(e.target.value)}
            placeholder="Kategori adı"
            required
          />
          <select
            value={yeniTur}
            onChange={(e) => setYeniTur(e.target.value as KategoriTuru)}
          >
            <option value="gider">Gider</option>
            <option value="gelir">Gelir</option>
          </select>
          <button type="submit" className="dugme-ana" disabled={islemSuruyor}>
            {duzenlenenId !== null ? 'Güncelle' : 'Ekle'}
          </button>
          {duzenlenenId !== null && (
            <button
              type="button"
              className="dugme-ikincil"
              onClick={() => {
                setDuzenlenenId(null);
                setYeniAd('');
                setYeniTur('gider');
              }}
            >
              Vazgeç
            </button>
          )}
        </form>

        {kategoriler.length === 0 ? (
          <p className="bilgi">Henüz varsayılan kategori tanımlanmamış.</p>
        ) : (
          <ul className="liste-kutusu">
            {kategoriler.map((kat) => (
              <li key={kat.id} className="liste-ogesi">
                <span>
                  <strong>{kat.ad}</strong> · {kat.tur}
                </span>
                <span className="eylem-grubu">
                  <button
                    type="button"
                    className="dugme-ikincil"
                    onClick={() => duzenlemeyeAl(kat)}
                  >
                    Düzenle
                  </button>
                  <button
                    type="button"
                    className="dugme-tehlike"
                    onClick={() => void kategoriSilIslem(kat.id)}
                  >
                    Sil
                  </button>
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
