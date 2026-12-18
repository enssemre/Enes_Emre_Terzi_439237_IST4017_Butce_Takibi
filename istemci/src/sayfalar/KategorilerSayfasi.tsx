import { useCallback, useEffect, useState } from 'react';
import { ApiHatasi } from '../api/istemci.ts';
import {
  kategoriArsivle,
  kategoriBagliKayitlariGetir,
  kategoriGeriYukle,
  kategoriGuncelle,
  kategoriOlustur,
  kategorileriGetir,
} from '../api/kategoriler.ts';
import { HataMesaji } from '../bilesenler/HataMesaji.tsx';
import { KategoriFormu } from '../bilesenler/KategoriFormu.tsx';
import { Yukleniyor } from '../bilesenler/Yukleniyor.tsx';
import { useOturum } from '../hooks/useOturum.ts';
import type {
  Kategori,
  KategoriBagliKayitOzeti,
  KategoriGirdi,
} from '../tipler.ts';
import { tlBicimle } from '../yardimcilar/paraFormat.ts';

export function KategorilerSayfasi() {
  const { token } = useOturum();

  const [sekme, setSekme] = useState<'aktif' | 'arsiv'>('aktif');
  const [kategoriler, setKategoriler] = useState<Kategori[]>([]);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [gonderiliyor, setGonderiliyor] = useState(false);
  const [hata, setHata] = useState<string | null>(null);
  const [bilgi, setBilgi] = useState<string | null>(null);
  const [duzenlenen, setDuzenlenen] = useState<Kategori | null>(null);
  const [bagliOzet, setBagliOzet] = useState<KategoriBagliKayitOzeti | null>(
    null,
  );

  const listeyiYukle = useCallback(
    async (signal?: AbortSignal) => {
      if (!token) return;
      setYukleniyor(true);
      try {
        const veri = await kategorileriGetir(token, sekme, undefined, signal);
        setKategoriler(veri);
        setHata(null);
      } catch (err: unknown) {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setHata(
          err instanceof ApiHatasi ? err.message : 'Kategoriler yüklenemedi.',
        );
      } finally {
        setYukleniyor(false);
      }
    },
    [sekme, token],
  );

  useEffect(() => {
    const denetleyici = new AbortController();
    void listeyiYukle(denetleyici.signal);
    return () => denetleyici.abort();
  }, [listeyiYukle]);

  async function kaydetIslem(veri: KategoriGirdi) {
    if (!token) return;
    setHata(null);
    setBilgi(null);
    setGonderiliyor(true);
    try {
      if (duzenlenen) {
        await kategoriGuncelle(duzenlenen.id, veri, token);
        setDuzenlenen(null);
        setBilgi('Kategori güncellendi.');
      } else {
        await kategoriOlustur(veri, token);
        setBilgi('Kişisel kategori eklendi.');
      }
      await listeyiYukle();
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi ? err.message : 'Kategori kaydedilemedi.',
      );
    } finally {
      setGonderiliyor(false);
    }
  }

  async function arsivleIslem(kategoriId: number) {
    if (!token) return;
    setHata(null);
    setBilgi(null);
    try {
      await kategoriArsivle(kategoriId, token);
      if (duzenlenen?.id === kategoriId) setDuzenlenen(null);
      setBilgi(
        'Kategori 30 gün arşive alındı. Tamamlanmış işlemleriniz korunur; süre dolduğunda bütçe ve tekrarlayan kurallar silinir.',
      );
      await listeyiYukle();
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi ? err.message : 'Kategori arşivlenemedi.',
      );
    }
  }

  async function geriYukleIslem(kategoriId: number) {
    if (!token) return;
    setHata(null);
    setBilgi(null);
    try {
      await kategoriGeriYukle(kategoriId, token);
      setBilgi('Kategori 30 günlük arşivden geri yüklendi.');
      await listeyiYukle();
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi ? err.message : 'Kategori geri yüklenemedi.',
      );
    }
  }

  async function bagliKayitGoster(kategoriId: number) {
    if (!token) return;
    try {
      const ozet = await kategoriBagliKayitlariGetir(kategoriId, token);
      setBagliOzet(ozet);
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi ? err.message : 'Bağlı kayıtlar alınamadı.',
      );
    }
  }

  return (
    <div className="sayfa-izgarasi">
      <section className="kart">
        <h1>Kategoriler</h1>
        <p className="bilgi">
          Varsayılan kategorileri kullanabilir veya kendi gelir/gider
          kategorilerinizi oluşturabilirsiniz. Kişisel kategoriler silindiğinde
          30 gün arşivde bekler; geçmiş işlemleriniz silinmez.
        </p>
        <HataMesaji mesaj={hata} />
        {bilgi && <p className="basari-kutusu">{bilgi}</p>}
        <KategoriFormu
          duzenlenen={duzenlenen}
          gonderiliyor={gonderiliyor}
          onKaydet={kaydetIslem}
          onIptal={() => setDuzenlenen(null)}
        />

        <div className="sekme-satiri">
          <div className="eylem-grubu">
            <button
              type="button"
              className={sekme === 'aktif' ? 'dugme-ana' : 'dugme-ikincil'}
              onClick={() => setSekme('aktif')}
            >
              Aktif Kategoriler
            </button>
            <button
              type="button"
              className={sekme === 'arsiv' ? 'dugme-ana' : 'dugme-ikincil'}
              onClick={() => setSekme('arsiv')}
            >
              30 Günlük Kişisel Arşiv
            </button>
          </div>
        </div>

        {yukleniyor ? (
          <Yukleniyor mesaj="Kategoriler yükleniyor…" />
        ) : kategoriler.length === 0 ? (
          <p className="bilgi">
            {sekme === 'aktif'
              ? 'Aktif kategori bulunmuyor.'
              : 'Arşivlenmiş kişisel kategoriniz yok.'}
          </p>
        ) : (
          <ul className="liste-kutusu">
            {kategoriler.map((kat) => (
              <li
                key={kat.id}
                className={`liste-ogesi ${kat.arsivlendiMi ? 'hesap-arsivli' : ''}`}
              >
                <div>
                  <strong>{kat.ad}</strong>{' '}
                  <span className="rozet">{kat.tur}</span>
                  <span className="rozet">
                    {kat.varsayilanMi ? 'Varsayılan' : 'Kişisel'}
                  </span>
                  {kat.arsivlendiMi && kat.kaliciSilmeZamani && (
                    <span className="rozet rozet-uyari">
                      Kalıcı silme: {kat.kaliciSilmeZamani.slice(0, 10)}
                    </span>
                  )}
                </div>

                <div className="eylem-grubu">
                  <button
                    type="button"
                    className="dugme-ikincil"
                    onClick={() => void bagliKayitGoster(kat.id)}
                  >
                    Bağlı Kayıtlar
                  </button>
                  {!kat.varsayilanMi && !kat.arsivlendiMi && (
                    <>
                      <button
                        type="button"
                        className="dugme-ikincil"
                        onClick={() => setDuzenlenen(kat)}
                      >
                        Düzenle
                      </button>
                      <button
                        type="button"
                        className="dugme-tehlike"
                        onClick={() => void arsivleIslem(kat.id)}
                      >
                        Arşive Al
                      </button>
                    </>
                  )}
                  {!kat.varsayilanMi && kat.arsivlendiMi && (
                    <button
                      type="button"
                      className="dugme-ana"
                      onClick={() => void geriYukleIslem(kat.id)}
                    >
                      Geri Yükle
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      {bagliOzet && (
        <section className="kart">
          <div className="sekme-satiri">
            <h2>
              Bağlı Kayıtlar (Salt-Okunur): {bagliOzet.kategori.ad}
            </h2>
            <button
              type="button"
              className="dugme-ikincil"
              onClick={() => setBagliOzet(null)}
            >
              Kapat
            </button>
          </div>
          <p className="bilgi">
            Tamamlanmış işlem sayısı: <strong>{bagliOzet.islemSayisi}</strong>{' '}
            · Bütçe sayısı: <strong>{bagliOzet.butceler.length}</strong> ·
            Tekrarlayan şablon sayısı:{' '}
            <strong>{bagliOzet.tekrarlayanlar.length}</strong>
          </p>
          {bagliOzet.butceler.length > 0 && (
            <ul className="liste-kutusu" style={{ marginBottom: '0.75rem' }}>
              {bagliOzet.butceler.map((b) => (
                <li key={b.id} className="liste-ogesi">
                  <span>Bütçe ({b.ay})</span>
                  <strong>{tlBicimle(b.sinirKurus)}</strong>
                </li>
              ))}
            </ul>
          )}
          {bagliOzet.tekrarlayanlar.length > 0 && (
            <ul className="liste-kutusu">
              {bagliOzet.tekrarlayanlar.map((t) => (
                <li key={t.id} className="liste-ogesi">
                  <span>
                    Tekrarlayan: {t.aciklama || 'Şablon'} (Sonraki:{' '}
                    {t.sonrakiTarih})
                  </span>
                  <strong>{tlBicimle(t.tutarKurus)}</strong>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  );
}
