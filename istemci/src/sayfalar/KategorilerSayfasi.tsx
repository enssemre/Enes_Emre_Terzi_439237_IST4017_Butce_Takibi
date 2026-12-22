import { useCallback, useEffect, useMemo, useState } from 'react';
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
  KategoriTuru,
} from '../tipler.ts';
import { tlBicimle } from '../yardimcilar/paraFormat.ts';

function kalanArsivGunu(kaliciSilmeZamani: string): number {
  const hedefMs = Date.parse(kaliciSilmeZamani);
  if (Number.isNaN(hedefMs)) return 0;
  const farkGun = Math.ceil((hedefMs - Date.now()) / (1000 * 60 * 60 * 24));
  return Math.max(0, farkGun);
}

export function KategorilerSayfasi() {
  const { token } = useOturum();

  const [turSekmesi, setTurSekmesi] = useState<KategoriTuru>('gider');
  const [durumSekmesi, setDurumSekmesi] = useState<'aktif' | 'arsiv'>('aktif');
  const [kategoriler, setKategoriler] = useState<Kategori[]>([]);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [gonderiliyor, setGonderiliyor] = useState(false);
  const [islemSuruyorId, setIslemSuruyorId] = useState<number | null>(null);
  const [arsivOnayId, setArsivOnayId] = useState<number | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [bilgi, setBilgi] = useState<string | null>(null);
  const [duzenlenen, setDuzenlenen] = useState<Kategori | null>(null);
  const [bagliOzet, setBagliOzet] = useState<KategoriBagliKayitOzeti | null>(
    null,
  );

  const giderKategorileri = useMemo(
    () => kategoriler.filter((k) => k.tur === 'gider'),
    [kategoriler],
  );
  const gelirKategorileri = useMemo(
    () => kategoriler.filter((k) => k.tur === 'gelir'),
    [kategoriler],
  );
  const gorunenKategoriler =
    turSekmesi === 'gider' ? giderKategorileri : gelirKategorileri;

  const listeyiYukle = useCallback(
    async (signal?: AbortSignal) => {
      if (!token) return;
      setYukleniyor(true);
      try {
        const veri = await kategorileriGetir(
          token,
          durumSekmesi,
          undefined,
          signal,
        );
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
    [durumSekmesi, token],
  );

  useEffect(() => {
    const denetleyici = new AbortController();
    void listeyiYukle(denetleyici.signal);
    return () => denetleyici.abort();
  }, [listeyiYukle]);

  async function kaydetIslem(veri: KategoriGirdi): Promise<boolean> {
    if (!token || gonderiliyor) return false;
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
        setBilgi(
          veri.tur === 'gelir'
            ? 'Kişisel gelir kategorisi eklendi.'
            : 'Kişisel gider kategorisi eklendi.',
        );
      }
      await listeyiYukle();
      return true;
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi ? err.message : 'Kategori kaydedilemedi.',
      );
      return false;
    } finally {
      setGonderiliyor(false);
    }
  }

  async function arsivleIslem(kategoriId: number) {
    if (!token || islemSuruyorId !== null) return;
    setHata(null);
    setBilgi(null);
    setIslemSuruyorId(kategoriId);
    try {
      await kategoriArsivle(kategoriId, token);
      setArsivOnayId(null);
      if (duzenlenen?.id === kategoriId) setDuzenlenen(null);
      setBilgi(
        'Kategori 30 gün arşive alındı. Tamamlanmış işlemleriniz korunur; süre dolduğunda bütçe ve tekrarlayan kurallar silinir.',
      );
      await listeyiYukle();
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi ? err.message : 'Kategori arşivlenemedi.',
      );
    } finally {
      setIslemSuruyorId(null);
    }
  }

  async function geriYukleIslem(kategoriId: number) {
    if (!token || islemSuruyorId !== null) return;
    setHata(null);
    setBilgi(null);
    setIslemSuruyorId(kategoriId);
    try {
      await kategoriGeriYukle(kategoriId, token);
      setBilgi('Kategori 30 günlük arşivden geri yüklendi.');
      await listeyiYukle();
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi ? err.message : 'Kategori geri yüklenemedi.',
      );
    } finally {
      setIslemSuruyorId(null);
    }
  }

  async function bagliKayitGoster(kategoriId: number) {
    if (!token) return;
    setHata(null);
    try {
      const ozet = await kategoriBagliKayitlariGetir(kategoriId, token);
      setBagliOzet(ozet);
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi ? err.message : 'Bağlı kayıtlar alınamadı.',
      );
    }
  }

  function duzenleSec(kat: Kategori) {
    setArsivOnayId(null);
    setDuzenlenen(kat);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  return (
    <div className="sayfa-izgarasi">
      <section className="kart">
        <div className="islem-sayfa-ust">
          <div>
            <div className="islem-baslik-satiri">
              <h1>Kategoriler</h1>
            </div>
            <p className="bilgi">
              Varsayılan ve kişisel kategorilerinizi gider ve gelir olarak ayrı
              sekmelerde yönetebilirsiniz. Arşivlenen kişisel kategoriler 30 gün
              boyunca geri yüklenebilir; tamamlanmış işlemleriniz korunur.
            </p>
          </div>
        </div>

        {hata && (
          <div className="islem-bildirim-alani">
            <HataMesaji mesaj={hata} />
            <button
              type="button"
              className="dugme-ikincil dugme-kucuk"
              onClick={() => void listeyiYukle()}
            >
              Tekrar Dene
            </button>
          </div>
        )}
        {bilgi && (
          <p className="basari-kutusu islem-bildirim-bosluk" role="status">
            {bilgi}
          </p>
        )}
      </section>

      <div className="kategoriler-ana-izgara">
        <section className="kart">
          <div className="kategoriler-liste-ust">
            <div
              className="kategori-tur-sekmeleri"
              role="tablist"
              aria-label="Kategori tür sekmeleri"
            >
              <button
                type="button"
                role="tab"
                aria-selected={turSekmesi === 'gider'}
                className={`kategori-sekme-dugme ${
                  turSekmesi === 'gider' ? 'aktif' : ''
                }`}
                onClick={() => {
                  setArsivOnayId(null);
                  setTurSekmesi('gider');
                }}
              >
                Gider ({giderKategorileri.length})
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={turSekmesi === 'gelir'}
                className={`kategori-sekme-dugme ${
                  turSekmesi === 'gelir' ? 'aktif' : ''
                }`}
                onClick={() => {
                  setArsivOnayId(null);
                  setTurSekmesi('gelir');
                }}
              >
                Gelir ({gelirKategorileri.length})
              </button>
            </div>

            <div
              className="eylem-grubu"
              role="group"
              aria-label="Kategori arşiv görünümü"
            >
              <button
                type="button"
                className={
                  durumSekmesi === 'aktif'
                    ? 'dugme-ana dugme-kucuk'
                    : 'dugme-ikincil dugme-kucuk'
                }
                onClick={() => {
                  setArsivOnayId(null);
                  setDurumSekmesi('aktif');
                }}
              >
                Aktif
              </button>
              <button
                type="button"
                className={
                  durumSekmesi === 'arsiv'
                    ? 'dugme-ana dugme-kucuk'
                    : 'dugme-ikincil dugme-kucuk'
                }
                onClick={() => {
                  setArsivOnayId(null);
                  setDurumSekmesi('arsiv');
                }}
              >
                30 Günlük Kişisel Arşiv
              </button>
            </div>
          </div>

          {yukleniyor ? (
            <Yukleniyor mesaj="Kategoriler yükleniyor…" />
          ) : gorunenKategoriler.length === 0 ? (
            <div className="bos-durum-kutusu" role="status">
              <p className="bilgi">
                {durumSekmesi === 'aktif'
                  ? `Bu sekmede aktif ${turSekmesi === 'gider' ? 'gider' : 'gelir'} kategorisi bulunmuyor.`
                  : `Arşivlenmiş kişisel ${turSekmesi === 'gider' ? 'gider' : 'gelir'} kategoriniz yok.`}
              </p>
            </div>
          ) : (
            <ul className="tekrarlayan-kart-listesi">
              {gorunenKategoriler.map((kat) => {
                const kisiselArsivli =
                  !kat.varsayilanMi &&
                  kat.arsivlendiMi &&
                  Boolean(kat.kaliciSilmeZamani);
                const kalanGun = kisiselArsivli
                  ? kalanArsivGunu(kat.kaliciSilmeZamani as string)
                  : null;
                const onayAcik = arsivOnayId === kat.id;
                const buKategoriIsleniyor = islemSuruyorId === kat.id;

                return (
                  <li
                    key={kat.id}
                    className={`kategori-satir-karti ${
                      kat.arsivlendiMi ? 'hesap-arsivli' : ''
                    } ${duzenlenen?.id === kat.id ? 'hesap-secili' : ''}`}
                  >
                    <div className="kategori-satir-ust">
                      <div className="tekrarlayan-oge-baslik-grubu">
                        <strong>{kat.ad}</strong>
                        <span
                          className={
                            kat.tur === 'gelir'
                              ? 'rozet rozet-basari'
                              : 'rozet rozet-tehlike'
                          }
                        >
                          {kat.tur === 'gelir' ? 'Gelir' : 'Gider'}
                        </span>
                        <span
                          className={
                            kat.varsayilanMi ? 'rozet rozet-bilgi' : 'rozet'
                          }
                        >
                          {kat.varsayilanMi ? 'Varsayılan' : 'Kişisel'}
                        </span>
                      </div>

                      <div className="eylem-grubu">
                        <button
                          type="button"
                          className="dugme-ikincil dugme-kucuk"
                          disabled={buKategoriIsleniyor}
                          onClick={() => void bagliKayitGoster(kat.id)}
                        >
                          Bağlı Kayıtlar
                        </button>
                        {!kat.varsayilanMi && !kat.arsivlendiMi && (
                          <>
                            <button
                              type="button"
                              className="dugme-ikincil dugme-kucuk"
                              disabled={islemSuruyorId !== null}
                              onClick={() => duzenleSec(kat)}
                            >
                              Düzenle
                            </button>
                            <button
                              type="button"
                              className="dugme-tehlike dugme-kucuk"
                              disabled={islemSuruyorId !== null}
                              onClick={() => setArsivOnayId(kat.id)}
                            >
                              Arşive Al
                            </button>
                          </>
                        )}
                        {!kat.varsayilanMi && kat.arsivlendiMi && (
                          <button
                            type="button"
                            className="dugme-ana dugme-kucuk"
                            disabled={islemSuruyorId !== null}
                            onClick={() => void geriYukleIslem(kat.id)}
                          >
                            {buKategoriIsleniyor
                              ? 'Geri Yükleniyor…'
                              : 'Geri Yükle'}
                          </button>
                        )}
                      </div>
                    </div>

                    {kisiselArsivli && kat.kaliciSilmeZamani && (
                      <p className="bilgi kategori-arsiv-bilgi">
                        <span className="rozet rozet-uyari">
                          30 Günlük Arşiv · {kalanGun} gün kaldı
                        </span>{' '}
                        Kalıcı silme:{' '}
                        <strong>{kat.kaliciSilmeZamani.slice(0, 10)}</strong> —
                        Tamamlanmış işlemleriniz korunur.
                      </p>
                    )}

                    {onayAcik && (
                      <div
                        className="onay-kutusu"
                        role="group"
                        aria-label="Kategori arşivleme onayı"
                      >
                        <p>
                          <strong>{kat.ad}</strong> kategorisi 30 gün arşive
                          alınacak. Süre sonunda bütçeler ve tekrarlayan
                          şablonlar silinir; tamamlanmış işlemleriniz{' '}
                          <strong>Silinmiş kategori: {kat.ad}</strong>{' '}
                          etiketiyle korunur.
                        </p>
                        <div className="eylem-grubu">
                          <button
                            type="button"
                            className="dugme-tehlike dugme-kucuk"
                            disabled={islemSuruyorId !== null}
                            onClick={() => void arsivleIslem(kat.id)}
                          >
                            {buKategoriIsleniyor
                              ? 'Arşivleniyor…'
                              : 'Arşive Almayı Onayla'}
                          </button>
                          <button
                            type="button"
                            className="dugme-ikincil dugme-kucuk"
                            disabled={buKategoriIsleniyor}
                            onClick={() => setArsivOnayId(null)}
                          >
                            Vazgeç
                          </button>
                        </div>
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        <section className="kart">
          <div className="tekrarlayan-kart-ust">
            <div className="islem-baslik-satiri">
              <h2 className="tekrarlayan-kart-baslik">
                {duzenlenen ? 'Kategoriyi Düzenle' : 'Yeni Kategori Ekle'}
              </h2>
              {duzenlenen && (
                <span className="rozet rozet-uyari">{duzenlenen.ad}</span>
              )}
            </div>
          </div>
          <KategoriFormu
            duzenlenen={duzenlenen}
            varsayilanTur={turSekmesi}
            gonderiliyor={gonderiliyor}
            onKaydet={kaydetIslem}
            onIptal={() => setDuzenlenen(null)}
          />
        </section>
      </div>

      {bagliOzet && (
        <section className="kart">
          <div className="tekrarlayan-kart-ust">
            <h2 className="tekrarlayan-kart-baslik">
              Bağlı Kayıtlar (Salt-Okunur): {bagliOzet.kategori.ad}
            </h2>
            <button
              type="button"
              className="dugme-ikincil dugme-kucuk"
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
                  <strong className="tutar-hucresi">
                    {tlBicimle(b.sinirKurus)}
                  </strong>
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
                  <strong className="tutar-hucresi">
                    {tlBicimle(t.tutarKurus)}
                  </strong>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  );
}
