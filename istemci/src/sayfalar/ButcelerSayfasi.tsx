import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router';
import {
  aylikKategoriRaporuGetir,
  butceGuncelle,
  butceOlustur,
  butceSil,
  butceleriGetir,
} from '../api/butceler.ts';
import { ApiHatasi } from '../api/istemci.ts';
import { kategorileriGetir } from '../api/kategoriler.ts';
import { ButceCubugu } from '../bilesenler/ButceCubugu.tsx';
import { HataMesaji } from '../bilesenler/HataMesaji.tsx';
import { Yukleniyor } from '../bilesenler/Yukleniyor.tsx';
import { useOturum } from '../hooks/useOturum.ts';
import type { AylikKategoriRaporu, Butce, Kategori } from '../tipler.ts';
import {
  kurusaCevir,
  kurusuGirdiMetnineCevir,
  tlBicimle,
} from '../yardimcilar/paraFormat.ts';

function gecerliAyStr(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
}

export function ButcelerSayfasi() {
  const { token } = useOturum();
  const [parametreler, setParametreler] = useSearchParams();
  const ay = parametreler.get('ay') ?? gecerliAyStr();

  const [butceler, setButceler] = useState<Butce[]>([]);
  const [rapor, setRapor] = useState<AylikKategoriRaporu | null>(null);
  const [giderKategorileri, setGiderKategorileri] = useState<Kategori[]>([]);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [hata, setHata] = useState<string | null>(null);
  const [bilgi, setBilgi] = useState<string | null>(null);

  const [seciliKategoriId, setSeciliKategoriId] = useState('');
  const [sinirMetin, setSinirMetin] = useState('');
  const [duzenlenenButceId, setDuzenlenenButceId] = useState<number | null>(
    null,
  );
  const [gonderiliyor, setGonderiliyor] = useState(false);

  const verileriYukle = useCallback(
    async (signal?: AbortSignal) => {
      if (!token) return;
      setYukleniyor(true);
      try {
        const [butceListesi, kategoriListesi, raporVeri] = await Promise.all([
          butceleriGetir(ay, token, signal),
          kategorileriGetir(token, 'aktif', 'gider', signal),
          aylikKategoriRaporuGetir(ay, token, signal),
        ]);
        setButceler(butceListesi);
        setGiderKategorileri(kategoriListesi);
        setRapor(raporVeri);
        setSeciliKategoriId((onceki) =>
          onceki || (kategoriListesi[0] ? String(kategoriListesi[0].id) : ''),
        );
        setHata(null);
      } catch (err: unknown) {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setHata(
          err instanceof ApiHatasi ? err.message : 'Bütçeler yüklenemedi.',
        );
      } finally {
        setYukleniyor(false);
      }
    },
    [ay, token],
  );

  useEffect(() => {
    const denetleyici = new AbortController();
    void verileriYukle(denetleyici.signal);
    return () => denetleyici.abort();
  }, [verileriYukle]);

  async function formGonder(e: FormEvent) {
    e.preventDefault();
    if (!token) return;
    setHata(null);
    setBilgi(null);

    const sinirKurus = kurusaCevir(sinirMetin);
    if (sinirKurus === null) {
      setHata('Geçerli bir aylık bütçe sınırı girin (ör. 2500,00).');
      return;
    }

    setGonderiliyor(true);
    try {
      if (duzenlenenButceId !== null) {
        await butceGuncelle(duzenlenenButceId, { sinirKurus }, token);
        setDuzenlenenButceId(null);
        setBilgi('Bütçe sınırı güncellendi.');
      } else {
        if (!seciliKategoriId) {
          setHata('Aktif bir gider kategorisi seçin.');
          return;
        }
        await butceOlustur(
          { kategoriId: Number(seciliKategoriId), ay, sinirKurus },
          token,
        );
        setBilgi('Aylık gider bütçesi eklendi.');
      }
      setSinirMetin('');
      await verileriYukle();
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi ? err.message : 'Bütçe kaydedilemedi.',
      );
    } finally {
      setGonderiliyor(false);
    }
  }

  async function silIslem(butceId: number) {
    if (!token) return;
    setHata(null);
    setBilgi(null);
    try {
      await butceSil(butceId, token);
      if (duzenlenenButceId === butceId) {
        setDuzenlenenButceId(null);
        setSinirMetin('');
      }
      setBilgi('Bütçe silindi.');
      await verileriYukle();
    } catch (err: unknown) {
      setHata(err instanceof ApiHatasi ? err.message : 'Bütçe silinemedi.');
    }
  }

  return (
    <div className="sayfa-izgarasi">
      <section className="kart">
        <div className="sekme-satiri">
          <h1>Aylık Gider Bütçeleri</h1>
          <label className="form-satiri" style={{ marginBottom: 0 }}>
            <span>Dönem</span>
            <input
              type="month"
              value={ay}
              onChange={(e) => setParametreler({ ay: e.target.value })}
            />
          </label>
        </div>
        <p className="bilgi">
          Aylık bütçeler yalnızca gider kategorileri için tanımlanır (%80 üstü
          turuncu, %100 üstü kırmızı).
        </p>

        <HataMesaji mesaj={hata} />
        {bilgi && <p className="basari-kutusu">{bilgi}</p>}

        <form className="form-satiri" onSubmit={formGonder}>
          {duzenlenenButceId === null && (
            <select
              aria-label="Gider kategorisi"
              value={seciliKategoriId}
              onChange={(e) => setSeciliKategoriId(e.target.value)}
              required
            >
              <option value="">Gider kategorisi seçin</option>
              {giderKategorileri.map((kat) => (
                <option key={kat.id} value={kat.id}>
                  {kat.ad}
                </option>
              ))}
            </select>
          )}
          <input
            type="text"
            value={sinirMetin}
            onChange={(e) => setSinirMetin(e.target.value)}
            placeholder="Sınır (TL, ör. 1000,00)"
            required
          />
          <button type="submit" className="dugme-ana" disabled={gonderiliyor}>
            {duzenlenenButceId !== null ? 'Sınırı Güncelle' : 'Bütçe Ekle'}
          </button>
          {duzenlenenButceId !== null && (
            <button
              type="button"
              className="dugme-ikincil"
              onClick={() => {
                setDuzenlenenButceId(null);
                setSinirMetin('');
              }}
            >
              Vazgeç
            </button>
          )}
        </form>

        {yukleniyor ? (
          <Yukleniyor mesaj="Bütçeler ve aylık harcamalar yükleniyor…" />
        ) : butceler.length === 0 ? (
          <p className="bilgi">{ay} dönemi için tanımlı gider bütçesi yok.</p>
        ) : (
          <ul className="liste-kutusu">
            {butceler.map((b) => (
              <li key={b.id} className="liste-ogesi">
                <div style={{ flex: '1 1 18rem' }}>
                  <div>
                    <strong>{b.kategoriAdi}</strong>{' '}
                    {b.kategoriArsivliMi && (
                      <span className="rozet rozet-uyari">
                        Arşivli (Salt-okunur)
                      </span>
                    )}
                    <span className="bilgi">
                      · Kalan: {tlBicimle(b.kalanKurus)}
                    </span>
                  </div>
                  <ButceCubugu harcanan={b.harcananKurus} sinir={b.sinirKurus} />
                </div>
                <div className="eylem-grubu">
                  {!b.kategoriArsivliMi && (
                    <button
                      type="button"
                      className="dugme-ikincil"
                      onClick={() => {
                        setDuzenlenenButceId(b.id);
                        setSinirMetin(kurusuGirdiMetnineCevir(b.sinirKurus));
                      }}
                    >
                      Düzenle
                    </button>
                  )}
                  <button
                    type="button"
                    className="dugme-tehlike"
                    onClick={() => void silIslem(b.id)}
                  >
                    Sil
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      {rapor && (
        <section className="kart">
          <h2>{rapor.ay} Dönemi Kategori Toplamları (SQL SUM/GROUP BY)</h2>
          <dl className="durum-listesi" style={{ marginBottom: '1rem' }}>
            <div>
              <dt>Toplam Gelir</dt>
              <dd>{tlBicimle(rapor.toplamGelirKurus)}</dd>
            </div>
            <div>
              <dt>Toplam Gider</dt>
              <dd className="metin-tehlike">
                {tlBicimle(rapor.toplamGiderKurus)}
              </dd>
            </div>
            <div>
              <dt>Dönem Neti</dt>
              <dd>{tlBicimle(rapor.netKurus)}</dd>
            </div>
          </dl>
          {rapor.kategoriler.length === 0 ? (
            <p className="bilgi">Bu dönemde henüz işlem kaydı yok.</p>
          ) : (
            <ul className="liste-kutusu">
              {rapor.kategoriler.map((k, idx) => (
                <li
                  key={`${k.kategoriId ?? 'silinmis'}-${k.tur}-${k.kategoriAdi}-${idx}`}
                  className="liste-ogesi"
                >
                  <span>
                    <strong
                      className={k.kategoriSilindiMi ? 'rozet rozet-uyari' : ''}
                    >
                      {k.kategoriAdi}
                    </strong>{' '}
                    <span className="rozet">{k.tur}</span>
                  </span>
                  <strong>{tlBicimle(k.toplamKurus)}</strong>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  );
}
