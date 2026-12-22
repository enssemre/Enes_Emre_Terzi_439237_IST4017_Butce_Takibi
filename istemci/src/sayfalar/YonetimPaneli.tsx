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

function kategoriTurEtiketi(tur: KategoriTuru): string {
  return tur === 'gelir' ? 'Gelir' : 'Gider';
}

function kategoriTurRozetSinifi(tur: KategoriTuru): string {
  return tur === 'gelir' ? 'rozet rozet-basari' : 'rozet rozet-tehlike';
}

export function YonetimPaneli() {
  const { token } = useOturum();

  const [ozet, setOzet] = useState<YonetimOzeti | null>(null);
  const [kategoriler, setKategoriler] = useState<VarsayilanKategori[]>([]);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [yuklemeHata, setYuklemeHata] = useState<string | null>(null);
  const [islemHata, setIslemHata] = useState<string | null>(null);
  const [bilgiMesaji, setBilgiMesaji] = useState<string | null>(null);

  const [yeniAd, setYeniAd] = useState('');
  const [yeniTur, setYeniTur] = useState<KategoriTuru>('gider');
  const [duzenlenenKategori, setDuzenlenenKategori] = useState<{
    id: number;
    ad: string;
  } | null>(null);
  const [islemSuruyor, setIslemSuruyor] = useState(false);

  const [onaylananArsivId, setOnaylananArsivId] = useState<number | null>(null);
  const [islemSuruyorId, setIslemSuruyorId] = useState<number | null>(null);

  const verileriYukle = useCallback(
    async (signal?: AbortSignal) => {
      if (!token) return;
      setYukleniyor(true);
      setYuklemeHata(null);
      try {
        const [ozetVeri, kategoriListesi] = await Promise.all([
          yonetimOzetiniGetir(token, signal),
          varsayilanKategorileriGetir(token, 'tumu', signal),
        ]);
        if (signal?.aborted) return;
        setOzet(ozetVeri);
        setKategoriler(kategoriListesi);
      } catch (err: unknown) {
        if (
          (err instanceof DOMException && err.name === 'AbortError') ||
          signal?.aborted
        ) {
          return;
        }
        setYuklemeHata(
          err instanceof ApiHatasi
            ? err.message
            : 'Yönetim verileri yüklenemedi.',
        );
      } finally {
        if (!signal?.aborted) {
          setYukleniyor(false);
        }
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
    if (!token || islemSuruyor) return;
    const temizAd = yeniAd.trim();
    if (!temizAd) {
      setIslemHata('Kategori adı boş olamaz.');
      return;
    }
    setIslemHata(null);
    setBilgiMesaji(null);
    setIslemSuruyor(true);
    try {
      if (duzenlenenKategori !== null) {
        await varsayilanKategoriGuncelle(
          duzenlenenKategori.id,
          { ad: temizAd, tur: yeniTur },
          token,
        );
        setBilgiMesaji('Varsayılan kategori güncellendi.');
      } else {
        await varsayilanKategoriEkle({ ad: temizAd, tur: yeniTur }, token);
        setBilgiMesaji('Varsayılan kategori eklendi.');
      }
      setYeniAd('');
      setYeniTur('gider');
      setDuzenlenenKategori(null);
      await verileriYukle();
    } catch (err: unknown) {
      setIslemHata(
        err instanceof ApiHatasi ? err.message : 'Kategori kaydedilemedi.',
      );
    } finally {
      setIslemSuruyor(false);
    }
  }

  async function kategoriArsivleIslem(kategoriId: number) {
    if (!token || islemSuruyorId !== null) return;
    setIslemHata(null);
    setBilgiMesaji(null);
    setIslemSuruyorId(kategoriId);
    try {
      const arsivlenen = await varsayilanKategoriArsivle(kategoriId, token);
      if (duzenlenenKategori?.id === kategoriId) {
        setDuzenlenenKategori(null);
        setYeniAd('');
        setYeniTur('gider');
      }
      setOnaylananArsivId(null);
      setBilgiMesaji(
        `"${arsivlenen.ad}" arşivlendi; geçmiş kullanıcı kayıtları korundu.`,
      );
      await verileriYukle();
    } catch (err: unknown) {
      setIslemHata(
        err instanceof ApiHatasi ? err.message : 'Kategori arşivlenemedi.',
      );
    } finally {
      setIslemSuruyorId(null);
    }
  }

  async function kategoriGeriYukleIslem(kategoriId: number) {
    if (!token || islemSuruyorId !== null) return;
    setIslemHata(null);
    setBilgiMesaji(null);
    setIslemSuruyorId(kategoriId);
    try {
      const yuklenen = await varsayilanKategoriGeriYukle(kategoriId, token);
      setBilgiMesaji(`"${yuklenen.ad}" arşivden geri yüklendi.`);
      await verileriYukle();
    } catch (err: unknown) {
      setIslemHata(
        err instanceof ApiHatasi ? err.message : 'Kategori geri yüklenemedi.',
      );
    } finally {
      setIslemSuruyorId(null);
    }
  }

  function duzenlemeyeAl(kategori: VarsayilanKategori) {
    setOnaylananArsivId(null);
    setIslemHata(null);
    setBilgiMesaji(null);
    setDuzenlenenKategori({ id: kategori.id, ad: kategori.ad });
    setYeniAd(kategori.ad);
    setYeniTur(kategori.tur);
  }

  function duzenlemeVazgec() {
    setDuzenlenenKategori(null);
    setYeniAd('');
    setYeniTur('gider');
    setIslemHata(null);
  }

  if (yukleniyor) {
    return <Yukleniyor mesaj="Yönetim paneli yükleniyor…" />;
  }

  if (yuklemeHata && ozet === null) {
    return (
      <section className="kart">
        <h1>Yönetim Paneli (Anonim Özet)</h1>
        <HataMesaji mesaj={yuklemeHata} />
        <button
          type="button"
          className="dugme-ikincil"
          onClick={() => void verileriYukle()}
        >
          Tekrar Dene
        </button>
      </section>
    );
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

        {(yuklemeHata || islemHata || bilgiMesaji) && (
          <div className="islem-bildirim-alani">
            <HataMesaji mesaj={yuklemeHata ?? islemHata} />
            {yuklemeHata && (
              <button
                type="button"
                className="dugme-ikincil dugme-kucuk"
                onClick={() => void verileriYukle()}
              >
                Tekrar Dene
              </button>
            )}
            {bilgiMesaji && (
              <div className="basari-kutusu" role="status">
                {bilgiMesaji}
              </div>
            )}
          </div>
        )}

        {ozet && (
          <dl className="hesap-ozet-izgara yonetim-ozet-izgara">
            <div className="hesap-ozet-kutu">
              <dt>Toplam Kullanıcı</dt>
              <dd>{ozet.toplamKullaniciSayisi}</dd>
            </div>
            <div className="hesap-ozet-kutu">
              <dt>Standart Kullanıcı</dt>
              <dd>{ozet.standartKullaniciSayisi}</dd>
            </div>
            <div className="hesap-ozet-kutu">
              <dt>Aktif Varsayılan Kategori</dt>
              <dd>{ozet.varsayilanKategoriSayisi}</dd>
            </div>
            <div className="hesap-ozet-kutu">
              <dt>Toplam Finans Hesabı</dt>
              <dd>{ozet.toplamHesapSayisi}</dd>
            </div>
            <div className="hesap-ozet-kutu">
              <dt>Toplam İşlem Adedi</dt>
              <dd>{ozet.toplamIslemSayisi}</dd>
            </div>
          </dl>
        )}
      </section>

      <section className="kart">
        <h2>
          {duzenlenenKategori !== null
            ? 'Varsayılan Kategoriyi Düzenle'
            : 'Yeni Varsayılan Kategori Ekle'}
        </h2>

        {duzenlenenKategori && (
          <div
            className="hesap-duzenleme-bandi"
            role="status"
            style={{ marginBottom: '0.85rem' }}
          >
            Düzenlenen kategori: <strong>{duzenlenenKategori.ad}</strong>
          </div>
        )}

        <form
          className="form-satiri yonetim-form-izgara"
          onSubmit={kategoriFormGonder}
        >
          <input
            type="text"
            aria-label="Varsayılan kategori adı"
            value={yeniAd}
            onChange={(e) => setYeniAd(e.target.value)}
            placeholder="Kategori adı"
            maxLength={80}
            disabled={islemSuruyor}
            required
          />
          <select
            aria-label="Varsayılan kategori türü"
            value={yeniTur}
            onChange={(e) => setYeniTur(e.target.value as KategoriTuru)}
            disabled={islemSuruyor}
          >
            <option value="gider">Gider</option>
            <option value="gelir">Gelir</option>
          </select>
          <button type="submit" className="dugme-ana" disabled={islemSuruyor}>
            {islemSuruyor
              ? 'Kaydediliyor…'
              : duzenlenenKategori !== null
                ? 'Güncelle'
                : 'Ekle'}
          </button>
          {duzenlenenKategori !== null && (
            <button
              type="button"
              className="dugme-ikincil"
              disabled={islemSuruyor}
              onClick={duzenlemeVazgec}
            >
              Vazgeç
            </button>
          )}
        </form>

        <h3>Aktif Varsayılan Kategoriler ({aktifKategoriler.length})</h3>
        {aktifKategoriler.length === 0 ? (
          <div className="bos-durum-kutusu">
            <p className="bilgi">Aktif varsayılan kategori bulunmuyor.</p>
          </div>
        ) : (
          <ul className="liste-kutusu">
            {aktifKategoriler.map((kat) => {
              const onayAcik = onaylananArsivId === kat.id;
              const buIslemSuruyor = islemSuruyorId === kat.id;
              return (
                <li key={kat.id} className="liste-ogesi">
                  <span className="butce-satir-baslik-grup">
                    <strong>{kat.ad}</strong>
                    <span className={kategoriTurRozetSinifi(kat.tur)}>
                      {kategoriTurEtiketi(kat.tur)}
                    </span>
                  </span>
                  {onayAcik ? (
                    <div
                      className="islem-satir-onay"
                      role="group"
                      aria-label="Arşivleme onayı"
                    >
                      <span>Arşivlensin mi?</span>
                      <button
                        type="button"
                        className="dugme-tehlike dugme-kucuk"
                        disabled={islemSuruyorId !== null}
                        onClick={() => void kategoriArsivleIslem(kat.id)}
                      >
                        {buIslemSuruyor ? 'Arşivleniyor…' : 'Evet, Arşive Al'}
                      </button>
                      <button
                        type="button"
                        className="dugme-ikincil dugme-kucuk"
                        disabled={islemSuruyorId !== null}
                        onClick={() => setOnaylananArsivId(null)}
                      >
                        Vazgeç
                      </button>
                    </div>
                  ) : (
                    <span className="eylem-grubu">
                      <button
                        type="button"
                        className="dugme-ikincil dugme-kucuk"
                        disabled={islemSuruyorId !== null}
                        onClick={() => duzenlemeyeAl(kat)}
                      >
                        Düzenle
                      </button>
                      <button
                        type="button"
                        className="dugme-tehlike dugme-kucuk"
                        disabled={islemSuruyorId !== null}
                        onClick={() => {
                          setIslemHata(null);
                          setBilgiMesaji(null);
                          setOnaylananArsivId(kat.id);
                        }}
                      >
                        Arşive Al
                      </button>
                    </span>
                  )}
                </li>
              );
            })}
          </ul>
        )}

        <h3 style={{ marginTop: '1.5rem' }}>
          Arşivli Varsayılan Kategoriler ({arsivliKategoriler.length})
        </h3>
        {arsivliKategoriler.length === 0 ? (
          <div className="bos-durum-kutusu">
            <p className="bilgi">Arşivlenmiş varsayılan kategori yok.</p>
          </div>
        ) : (
          <ul className="liste-kutusu">
            {arsivliKategoriler.map((kat) => {
              const buIslemSuruyor = islemSuruyorId === kat.id;
              return (
                <li key={kat.id} className="liste-ogesi hesap-arsivli">
                  <span className="butce-satir-baslik-grup">
                    <strong>{kat.ad}</strong>
                    <span className={kategoriTurRozetSinifi(kat.tur)}>
                      {kategoriTurEtiketi(kat.tur)}
                    </span>
                    <span className="rozet rozet-uyari">Arşivli</span>
                  </span>
                  <button
                    type="button"
                    className="dugme-ana dugme-kucuk"
                    disabled={islemSuruyorId !== null}
                    onClick={() => void kategoriGeriYukleIslem(kat.id)}
                  >
                    {buIslemSuruyor ? 'Yükleniyor…' : 'Geri Yükle'}
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </div>
  );
}
