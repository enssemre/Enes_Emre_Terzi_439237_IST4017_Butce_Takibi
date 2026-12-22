import { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router';
import { csvDisaAktar } from '../api/csvAktarim.ts';
import { hesaplariGetir } from '../api/hesaplar.ts';
import { islemleriGetir, islemSil } from '../api/islemler.ts';
import { ApiHatasi } from '../api/istemci.ts';
import { kategorileriGetir } from '../api/kategoriler.ts';
import { HataMesaji } from '../bilesenler/HataMesaji.tsx';
import { IslemListesi } from '../bilesenler/IslemListesi.tsx';
import { Yukleniyor } from '../bilesenler/Yukleniyor.tsx';
import { useOturum } from '../hooks/useOturum.ts';
import type { Hesap, Islem, IslemTuru, Kategori } from '../tipler.ts';

const SAYFA_BOYUTU = 10;

export function IslemlerSayfasi() {
  const { token } = useOturum();
  const [parametreler, setParametreler] = useSearchParams();

  const baslangic = parametreler.get('baslangic') ?? '';
  const bitis = parametreler.get('bitis') ?? '';
  const hesapId = parametreler.get('hesapId') ?? '';
  const kategoriId = parametreler.get('kategoriId') ?? '';
  const tur = (parametreler.get('tur') ?? '') as IslemTuru | '';
  const sayfa = Math.max(1, Number(parametreler.get('sayfa') ?? '1') || 1);

  const [islemler, setIslemler] = useState<Islem[]>([]);
  const [toplam, setToplam] = useState(0);
  const [hesaplar, setHesaplar] = useState<Hesap[]>([]);
  const [kategoriler, setKategoriler] = useState<Kategori[]>([]);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [siliniyorId, setSiliniyorId] = useState<number | null>(null);
  const [csvIndiriliyor, setCsvIndiriliyor] = useState(false);
  const [hata, setHata] = useState<string | null>(null);
  const [bilgi, setBilgi] = useState<string | null>(null);

  const aktifFiltreSayisi = [
    baslangic,
    bitis,
    hesapId,
    kategoriId,
    tur,
  ].filter(Boolean).length;
  const aktifFiltreVar = aktifFiltreSayisi > 0;

  const verileriYukle = useCallback(
    async (signal?: AbortSignal) => {
      if (!token) return;
      setYukleniyor(true);
      try {
        const [islemYanit, hesapListesi, kategoriListesi] = await Promise.all([
          islemleriGetir(
            {
              baslangic: baslangic || undefined,
              bitis: bitis || undefined,
              hesapId: hesapId || undefined,
              kategoriId: kategoriId || undefined,
              tur,
              sayfa,
              boyut: SAYFA_BOYUTU,
            },
            token,
            signal,
          ),
          hesaplariGetir(token, 'tumu', signal),
          kategorileriGetir(token, 'tumu', undefined, signal),
        ]);
        setIslemler(islemYanit.kayitlar);
        setToplam(islemYanit.toplam);
        setHesaplar(hesapListesi);
        setKategoriler(kategoriListesi);
        setHata(null);
      } catch (err: unknown) {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setHata(
          err instanceof ApiHatasi ? err.message : 'İşlemler yüklenemedi.',
        );
      } finally {
        setYukleniyor(false);
      }
    },
    [baslangic, bitis, hesapId, kategoriId, sayfa, token, tur],
  );

  useEffect(() => {
    const denetleyici = new AbortController();
    void verileriYukle(denetleyici.signal);
    return () => denetleyici.abort();
  }, [verileriYukle]);

  function filtreGuncelle(anahtar: string, deger: string) {
    setBilgi(null);
    const yeni = new URLSearchParams(parametreler);
    if (deger) {
      yeni.set(anahtar, deger);
    } else {
      yeni.delete(anahtar);
    }
    yeni.set('sayfa', '1');
    setParametreler(yeni);
  }

  function filtreleriTemizle() {
    setBilgi(null);
    setParametreler({ sayfa: '1' });
  }

  function sayfaDegistir(yeniSayfa: number) {
    const yeni = new URLSearchParams(parametreler);
    yeni.set('sayfa', String(yeniSayfa));
    setParametreler(yeni);
  }

  async function silIslem(islemId: number) {
    if (!token || siliniyorId !== null) return;
    setHata(null);
    setBilgi(null);
    setSiliniyorId(islemId);
    try {
      await islemSil(islemId, token);
      setBilgi('İşlem silindi.');
      await verileriYukle();
    } catch (err: unknown) {
      setHata(err instanceof ApiHatasi ? err.message : 'İşlem silinemedi.');
    } finally {
      setSiliniyorId(null);
    }
  }

  async function disaAktarIslem() {
    if (!token || csvIndiriliyor) return;
    setHata(null);
    setBilgi(null);
    setCsvIndiriliyor(true);
    try {
      const { blob, dosyaAdi } = await csvDisaAktar(
        {
          baslangic: baslangic || undefined,
          bitis: bitis || undefined,
          hesapId: hesapId || undefined,
          kategoriId: kategoriId || undefined,
          tur,
        },
        token,
      );
      const url = URL.createObjectURL(blob);
      const baglanti = document.createElement('a');
      baglanti.href = url;
      baglanti.download = dosyaAdi;
      document.body.appendChild(baglanti);
      baglanti.click();
      baglanti.remove();
      URL.revokeObjectURL(url);
      setBilgi(`CSV dosyası indirildi: ${dosyaAdi}`);
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi
          ? err.message
          : 'CSV dışa aktarma başarısız oldu.',
      );
    } finally {
      setCsvIndiriliyor(false);
    }
  }

  const toplamSayfa = Math.max(1, Math.ceil(toplam / SAYFA_BOYUTU));

  return (
    <div className="sayfa-izgarasi">
      <section className="kart">
        <div className="islem-sayfa-ust">
          <div>
            <div className="islem-baslik-satiri">
              <h1>İşlemler</h1>
              <span className="rozet">{toplam} kayıt</span>
            </div>
            <p className="bilgi">
              Gelir, gider, kredi ödemesi ve faiz hareketlerinizi tarih aralığı,
              hesap, kategori ve türe göre filtreleyip yönetebilirsiniz.
            </p>
          </div>
          <Link to="/islemler/yeni" className="baglanti-dugme islem-ekle-dugme">
            + Yeni İşlem Ekle
          </Link>
        </div>

        <div
          className="islem-filtre-cubugu"
          role="search"
          aria-label="İşlem filtreleri"
        >
          <div
            className="tarih-aralik-kompakt"
            role="group"
            aria-label="Tarih aralığı"
          >
            <label className="islem-filtre-alan">
              <span>Başlangıç</span>
              <input
                type="date"
                className={baslangic ? 'filtre-aktif' : undefined}
                value={baslangic}
                onChange={(e) => filtreGuncelle('baslangic', e.target.value)}
              />
            </label>
            <label className="islem-filtre-alan">
              <span>Bitiş</span>
              <input
                type="date"
                className={bitis ? 'filtre-aktif' : undefined}
                value={bitis}
                onChange={(e) => filtreGuncelle('bitis', e.target.value)}
              />
            </label>
          </div>

          <label className="islem-filtre-alan">
            <span>Hesap</span>
            <select
              className={hesapId ? 'filtre-aktif' : undefined}
              value={hesapId}
              onChange={(e) => filtreGuncelle('hesapId', e.target.value)}
            >
              <option value="">Tümü</option>
              {hesaplar.map((h) => (
                <option key={h.id} value={h.id}>
                  {h.ad}
                </option>
              ))}
            </select>
          </label>

          <label className="islem-filtre-alan">
            <span>Kategori</span>
            <select
              className={kategoriId ? 'filtre-aktif' : undefined}
              value={kategoriId}
              onChange={(e) => filtreGuncelle('kategoriId', e.target.value)}
            >
              <option value="">Tümü</option>
              {kategoriler.map((k) => (
                <option key={k.id} value={k.id}>
                  {k.ad} ({k.tur === 'gelir' ? 'Gelir' : 'Gider'})
                </option>
              ))}
            </select>
          </label>

          <label className="islem-filtre-alan">
            <span>Tür</span>
            <select
              className={tur ? 'filtre-aktif' : undefined}
              value={tur}
              onChange={(e) => filtreGuncelle('tur', e.target.value)}
            >
              <option value="">Tümü</option>
              <option value="gelir">Gelir</option>
              <option value="gider">Gider</option>
              <option value="kredi_odemesi">Kredi Ödemesi</option>
              <option value="kredi_faizi">Kredi Faizi</option>
            </select>
          </label>

          <div className="islem-filtre-eylem">
            <button
              type="button"
              className="dugme-ikincil"
              disabled={!aktifFiltreVar}
              onClick={filtreleriTemizle}
            >
              {aktifFiltreVar
                ? `Süzgeçleri Temizle (${aktifFiltreSayisi})`
                : 'Süzgeçleri Temizle'}
            </button>
          </div>
        </div>

        {hata && (
          <div className="islem-bildirim-alani">
            <HataMesaji mesaj={hata} />
            <button
              type="button"
              className="dugme-ikincil dugme-kucuk"
              onClick={() => void verileriYukle()}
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

        <div className="islem-gecmisi-alani">
          {yukleniyor ? (
            <Yukleniyor mesaj="İşlemler yükleniyor…" />
          ) : (
            <IslemListesi
              islemler={islemler}
              onSil={silIslem}
              siliniyorId={siliniyorId}
              aktifFiltreVar={aktifFiltreVar}
              onFiltreleriTemizle={filtreleriTemizle}
            />
          )}
        </div>

        <nav className="sayfalama-cubugu" aria-label="İşlem sayfaları">
          <button
            type="button"
            className="dugme-ikincil"
            disabled={sayfa <= 1}
            onClick={() => sayfaDegistir(sayfa - 1)}
          >
            ← Önceki
          </button>
          <span className="bilgi">
            Sayfa <strong>{sayfa}</strong> / {toplamSayfa} · {toplam} kayıt
          </span>
          <button
            type="button"
            className="dugme-ikincil"
            disabled={sayfa >= toplamSayfa}
            onClick={() => sayfaDegistir(sayfa + 1)}
          >
            Sonraki →
          </button>
        </nav>
      </section>

      <section className="kart csv-alt-kart">
        <div className="csv-alt-satir">
          <div>
            <h2>CSV Dışa / İçe Aktarma</h2>
            <p className="bilgi">
              {aktifFiltreVar
                ? 'Dışa aktarma işlemi seçili süzgeçlere göre CSV dosyası indirir; banka veya kredi kartı ekstrenizi toplu aktarabilirsiniz.'
                : 'Tüm işlemlerinizi CSV olarak indirebilir veya banka/kredi kartı ekstrenizi önizleyerek toplu içe aktarabilirsiniz.'}
            </p>
          </div>
          <div className="eylem-grubu">
            <button
              type="button"
              className="dugme-ikincil"
              disabled={csvIndiriliyor}
              onClick={() => void disaAktarIslem()}
            >
              {csvIndiriliyor ? 'İndiriliyor…' : 'CSV Dışa Aktar'}
            </button>
            <Link
              to="/islemler/csv"
              className="dugme-ikincil baglanti-ikincil"
            >
              CSV İçe Aktar
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
