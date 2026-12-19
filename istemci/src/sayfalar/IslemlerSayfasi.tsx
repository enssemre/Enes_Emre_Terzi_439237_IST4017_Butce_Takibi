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
  const [csvIndiriliyor, setCsvIndiriliyor] = useState(false);
  const [hata, setHata] = useState<string | null>(null);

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
    const yeni = new URLSearchParams(parametreler);
    if (deger) {
      yeni.set(anahtar, deger);
    } else {
      yeni.delete(anahtar);
    }
    yeni.set('sayfa', '1');
    setParametreler(yeni);
  }

  function sayfaDegistir(yeniSayfa: number) {
    const yeni = new URLSearchParams(parametreler);
    yeni.set('sayfa', String(yeniSayfa));
    setParametreler(yeni);
  }

  async function silIslem(islemId: number) {
    if (!token) return;
    setHata(null);
    try {
      await islemSil(islemId, token);
      await verileriYukle();
    } catch (err: unknown) {
      setHata(err instanceof ApiHatasi ? err.message : 'İşlem silinemedi.');
    }
  }

  async function disaAktarIslem() {
    if (!token) return;
    setHata(null);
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
        <div className="sekme-satiri">
          <h1>İşlemler ({toplam})</h1>
          <div className="eylem-grubu">
            <button
              type="button"
              className="dugme-ikincil"
              disabled={csvIndiriliyor}
              onClick={() => void disaAktarIslem()}
            >
              {csvIndiriliyor ? 'İndiriliyor…' : 'CSV Dışa Aktar'}
            </button>
            <Link to="/islemler/csv" className="dugme-ikincil">
              CSV İçe Aktar
            </Link>
            <Link to="/islemler/yeni" className="baglanti-dugme">
              Yeni İşlem Ekle
            </Link>
          </div>
        </div>

        <HataMesaji mesaj={hata} />

        <div className="form-satiri">
          <label className="form-alani">
            <span>Başlangıç</span>
            <input
              type="date"
              value={baslangic}
              onChange={(e) => filtreGuncelle('baslangic', e.target.value)}
            />
          </label>
          <label className="form-alani">
            <span>Bitiş</span>
            <input
              type="date"
              value={bitis}
              onChange={(e) => filtreGuncelle('bitis', e.target.value)}
            />
          </label>
          <label className="form-alani">
            <span>Hesap</span>
            <select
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
          <label className="form-alani">
            <span>Kategori</span>
            <select
              value={kategoriId}
              onChange={(e) => filtreGuncelle('kategoriId', e.target.value)}
            >
              <option value="">Tümü</option>
              {kategoriler.map((k) => (
                <option key={k.id} value={k.id}>
                  {k.ad} ({k.tur})
                </option>
              ))}
            </select>
          </label>
          <label className="form-alani">
            <span>Tür</span>
            <select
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
        </div>

        {yukleniyor ? (
          <Yukleniyor mesaj="İşlemler yükleniyor…" />
        ) : (
          <IslemListesi islemler={islemler} onSil={silIslem} />
        )}

        <div className="sekme-satiri" style={{ marginTop: '1rem', marginBottom: 0 }}>
          <button
            type="button"
            className="dugme-ikincil"
            disabled={sayfa <= 1}
            onClick={() => sayfaDegistir(sayfa - 1)}
          >
            Önceki
          </button>
          <span className="bilgi">
            Sayfa {sayfa} / {toplamSayfa}
          </span>
          <button
            type="button"
            className="dugme-ikincil"
            disabled={sayfa >= toplamSayfa}
            onClick={() => sayfaDegistir(sayfa + 1)}
          >
            Sonraki
          </button>
        </div>
      </section>
    </div>
  );
}
