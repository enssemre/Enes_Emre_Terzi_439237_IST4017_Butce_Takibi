import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { ApiHatasi } from '../api/istemci.ts';
import {
  varsayilanKategoriArsivle,
  varsayilanKategoriEkle,
  varsayilanKategoriGeriYukle,
  varsayilanKategoriGuncelle,
  varsayilanKategorileriGetir,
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
  const [bilgiMesaji, setBilgiMesaji] = useState<string | null>(null);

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
          varsayilanKategorileriGetir(token, 'tumu', signal),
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
    setBilgiMesaji(null);
    setIslemSuruyor(true);
    try {
      if (duzenlenenId !== null) {
        await varsayilanKategoriGuncelle(
          duzenlenenId,
          { ad: yeniAd.trim(), tur: yeniTur },
          token,
        );
        setBilgiMesaji('Varsayılan kategori güncellendi.');
      } else {
        await varsayilanKategoriEkle(
          { ad: yeniAd.trim(), tur: yeniTur },
          token,
        );
        setBilgiMesaji('Varsayılan kategori eklendi.');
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

  async function kategoriArsivleIslem(kategoriId: number) {
    if (!token) return;
    setHata(null);
    setBilgiMesaji(null);
    try {
      const arsivlenen = await varsayilanKategoriArsivle(kategoriId, token);
      if (duzenlenenId === kategoriId) {
        setDuzenlenenId(null);
        setYeniAd('');
      }
      setBilgiMesaji(
        `"${arsivlenen.ad}" arşivlendi; geçmiş kullanıcı kayıtları korundu.`,
      );
      await verileriYukle();
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi ? err.message : 'Kategori arşivlenemedi.',
      );
    }
  }

  async function kategoriGeriYukleIslem(kategoriId: number) {
    if (!token) return;
    setHata(null);
    setBilgiMesaji(null);
    try {
      const yuklenen = await varsayilanKategoriGeriYukle(kategoriId, token);
      setBilgiMesaji(`"${yuklenen.ad}" arşivden geri yüklendi.`);
      await verileriYukle();
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi ? err.message : 'Kategori geri yüklenemedi.',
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

  const aktifKategoriler = kategoriler.filter((k) => !k.arsivlendiMi);
  const arsivliKategoriler = kategoriler.filter((k) => k.arsivlendiMi);

  return (
    <div className="sayfa-izgarasi">
      <section className="kart">
        <h1>Yönetim Paneli (Anonim Özet)</h1>
        <p className="bilgi">
          Gizlilik kuralı gereği yönetici yalnızca sistem geneli anonim sayıları
          ve varsayılan kategorileri görür; kişisel hesap, işlem veya bakiye
          ayrıntıları görüntülenmez. Varsayılan kategoriler geçmiş kullanıcı
          kayıtlarını korumak için kalıcı silinmez, arşivlenir.
        </p>
        <HataMesaji mesaj={hata} />
        {bilgiMesaji && <p className="basari-kutusu">{bilgiMesaji}</p>}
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
              <dt>Aktif Varsayılan Kategori</dt>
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

        <h3>Aktif Varsayılan Kategoriler ({aktifKategoriler.length})</h3>
        {aktifKategoriler.length === 0 ? (
          <p className="bilgi">Aktif varsayılan kategori bulunmuyor.</p>
        ) : (
          <ul className="liste-kutusu">
            {aktifKategoriler.map((kat) => (
              <li key={kat.id} className="liste-ogesi">
                <span>
                  <strong>{kat.ad}</strong> · <span className="rozet">{kat.tur}</span>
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
                    onClick={() => void kategoriArsivleIslem(kat.id)}
                  >
                    Arşive Al
                  </button>
                </span>
              </li>
            ))}
          </ul>
        )}

        <h3 style={{ marginTop: '1.5rem' }}>
          Arşivli Varsayılan Kategoriler ({arsivliKategoriler.length})
        </h3>
        {arsivliKategoriler.length === 0 ? (
          <p className="bilgi">Arşivlenmiş varsayılan kategori yok.</p>
        ) : (
          <ul className="liste-kutusu">
            {arsivliKategoriler.map((kat) => (
              <li key={kat.id} className="liste-ogesi hesap-arsivli">
                <span>
                  <strong>{kat.ad}</strong> ·{' '}
                  <span className="rozet">{kat.tur}</span>{' '}
                  <span className="rozet rozet-uyari">Arşivli</span>
                </span>
                <button
                  type="button"
                  className="dugme-ana"
                  onClick={() => void kategoriGeriYukleIslem(kat.id)}
                >
                  Geri Yükle
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
