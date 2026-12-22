import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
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
import type {
  AylikKategoriRaporu,
  Butce,
  IslemTuru,
  Kategori,
} from '../tipler.ts';
import {
  kurusaCevir,
  kurusuGirdiMetnineCevir,
  tlBicimle,
} from '../yardimcilar/paraFormat.ts';
import { ayDegistir } from '../yardimcilar/raporYardimcilari.ts';

function bugununAyi(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
}

function gecerliAyCoz(deger: string | null): string {
  if (deger && /^\d{4}-(0[1-9]|1[0-2])$/.test(deger)) {
    return deger;
  }
  return bugununAyi();
}

function turRozetBilgisi(tur: IslemTuru): { etiket: string; sinif: string } {
  if (tur === 'gelir') return { etiket: 'Gelir', sinif: 'rozet-basari' };
  if (tur === 'gider') return { etiket: 'Gider', sinif: 'rozet-tehlike' };
  if (tur === 'kredi_faizi') {
    return { etiket: 'Kredi Faizi', sinif: 'rozet-uyari' };
  }
  return { etiket: 'Kredi Ödemesi', sinif: 'rozet-bilgi' };
}

interface DuzenlenenButce {
  id: number;
  ay: string;
  kategoriAdi: string;
}

export function ButcelerSayfasi() {
  const { token } = useOturum();
  const [parametreler, setParametreler] = useSearchParams();
  const seciliAy = gecerliAyCoz(parametreler.get('ay'));

  const ayGuncelle = useCallback(
    (yeniAy: string) => {
      if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(yeniAy)) return;
      setParametreler((onceki) => {
        const yeni = new URLSearchParams(onceki);
        yeni.set('ay', yeniAy);
        return yeni;
      });
    },
    [setParametreler],
  );

  const [butceler, setButceler] = useState<Butce[]>([]);
  const [rapor, setRapor] = useState<AylikKategoriRaporu | null>(null);
  const [giderKategorileri, setGiderKategorileri] = useState<Kategori[]>([]);
  const [yuklenenAy, setYuklenenAy] = useState<string | null>(null);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [yuklemeHata, setYuklemeHata] = useState<string | null>(null);
  const [islemHata, setIslemHata] = useState<string | null>(null);
  const [bilgi, setBilgi] = useState<string | null>(null);

  const [seciliKategoriId, setSeciliKategoriId] = useState('');
  const [sinirMetin, setSinirMetin] = useState('');
  const [duzenlenenButce, setDuzenlenenButce] =
    useState<DuzenlenenButce | null>(null);
  const [gonderiliyor, setGonderiliyor] = useState(false);

  const [onaylananSilmeId, setOnaylananSilmeId] = useState<number | null>(null);
  const [siliniyorId, setSiliniyorId] = useState<number | null>(null);

  const istekNoRef = useRef(0);

  const verileriYukle = useCallback(
    async (signal?: AbortSignal) => {
      if (!token) return;
      const mevcutIstek = ++istekNoRef.current;
      const hedefAy = seciliAy;
      setYukleniyor(true);
      setYuklemeHata(null);
      setButceler([]);
      setRapor(null);
      setYuklenenAy(null);
      try {
        const [butceListesi, kategoriListesi, raporVeri] = await Promise.all([
          butceleriGetir(hedefAy, token, signal),
          kategorileriGetir(token, 'aktif', 'gider', signal),
          aylikKategoriRaporuGetir(hedefAy, token, signal),
        ]);
        if (istekNoRef.current !== mevcutIstek || signal?.aborted) return;
        setButceler(butceListesi);
        setGiderKategorileri(kategoriListesi);
        setRapor(raporVeri);
        setYuklenenAy(hedefAy);
        setSeciliKategoriId((onceki) => {
          if (onceki && kategoriListesi.some((k) => String(k.id) === onceki)) {
            return onceki;
          }
          return kategoriListesi[0] ? String(kategoriListesi[0].id) : '';
        });
      } catch (err: unknown) {
        if (
          (err instanceof DOMException && err.name === 'AbortError') ||
          istekNoRef.current !== mevcutIstek ||
          signal?.aborted
        ) {
          return;
        }
        setButceler([]);
        setRapor(null);
        setYuklenenAy(null);
        setYuklemeHata(
          err instanceof ApiHatasi ? err.message : 'Bütçeler yüklenemedi.',
        );
      } finally {
        if (istekNoRef.current === mevcutIstek && !signal?.aborted) {
          setYukleniyor(false);
        }
      }
    },
    [seciliAy, token],
  );

  useEffect(() => {
    setDuzenlenenButce(null);
    setSinirMetin('');
    setOnaylananSilmeId(null);
    setIslemHata(null);
    setBilgi(null);
  }, [seciliAy]);

  useEffect(() => {
    const denetleyici = new AbortController();
    void verileriYukle(denetleyici.signal);
    return () => denetleyici.abort();
  }, [verileriYukle]);

  const veriHazir = !yukleniyor && !yuklemeHata && yuklenenAy === seciliAy;

  async function formGonder(e: FormEvent) {
    e.preventDefault();
    if (!token || gonderiliyor || yukleniyor) return;
    setIslemHata(null);
    setBilgi(null);

    const hedefAy = seciliAy;
    if (duzenlenenButce !== null && duzenlenenButce.ay !== hedefAy) {
      setDuzenlenenButce(null);
      setSinirMetin('');
      setIslemHata('Seçili dönem değiştiği için düzenleme iptal edildi.');
      return;
    }

    const sinirKurus = kurusaCevir(sinirMetin);
    if (sinirKurus === null || sinirKurus <= 0) {
      setIslemHata('Geçerli bir aylık bütçe sınırı girin (ör. 2500,00).');
      return;
    }

    setGonderiliyor(true);
    try {
      if (duzenlenenButce !== null) {
        await butceGuncelle(duzenlenenButce.id, { sinirKurus }, token);
        setDuzenlenenButce(null);
        setBilgi('Bütçe sınırı güncellendi.');
      } else {
        if (!seciliKategoriId) {
          setIslemHata('Aktif bir gider kategorisi seçin.');
          return;
        }
        await butceOlustur(
          { kategoriId: Number(seciliKategoriId), ay: hedefAy, sinirKurus },
          token,
        );
        setBilgi(`${hedefAy} dönemi için aylık gider bütçesi eklendi.`);
      }
      setSinirMetin('');
      await verileriYukle();
    } catch (err: unknown) {
      setIslemHata(
        err instanceof ApiHatasi ? err.message : 'Bütçe kaydedilemedi.',
      );
    } finally {
      setGonderiliyor(false);
    }
  }

  async function silIslem(butceId: number) {
    if (!token || siliniyorId !== null) return;
    setIslemHata(null);
    setBilgi(null);
    setSiliniyorId(butceId);
    try {
      await butceSil(butceId, token);
      if (duzenlenenButce?.id === butceId) {
        setDuzenlenenButce(null);
        setSinirMetin('');
      }
      setOnaylananSilmeId(null);
      setBilgi('Bütçe silindi.');
      await verileriYukle();
    } catch (err: unknown) {
      setIslemHata(
        err instanceof ApiHatasi ? err.message : 'Bütçe silinemedi.',
      );
    } finally {
      setSiliniyorId(null);
    }
  }

  function duzenlemeBaslat(butce: Butce) {
    setOnaylananSilmeId(null);
    setIslemHata(null);
    setBilgi(null);
    setDuzenlenenButce({
      id: butce.id,
      ay: butce.ay,
      kategoriAdi: butce.kategoriAdi,
    });
    setSinirMetin(kurusuGirdiMetnineCevir(butce.sinirKurus));
  }

  function duzenlemeVazgec() {
    setDuzenlenenButce(null);
    setSinirMetin('');
    setIslemHata(null);
  }

  return (
    <div className="sayfa-izgarasi">
      <section className="kart">
        <div className="islem-sayfa-ust butce-sayfa-ust">
          <div className="butce-sayfa-baslik">
            <h1>Aylık Gider Bütçeleri</h1>
            <p className="bilgi">
              Aylık harcama sınırları yalnızca gider kategorileri için
              tanımlanır; %80 kullanımında uyarı, %100 kullanımında aşım
              gösterilir.
            </p>
          </div>

          <div
            className="ay-secici-kompakt"
            role="group"
            aria-label="Dönem seçici"
          >
            <button
              type="button"
              className="dugme-ikincil ay-secici-dugme"
              onClick={() => ayGuncelle(ayDegistir(seciliAy, -1))}
            >
              ← Önceki
            </button>
            <label className="ay-secici-etiket">
              <span className="ekran-okuyucu">İncelenen Ay</span>
              <input
                type="month"
                className="ay-secici-girdi"
                aria-label="İncelenen ay"
                value={seciliAy}
                onChange={(e) => ayGuncelle(e.target.value)}
              />
            </label>
            <button
              type="button"
              className="dugme-ikincil ay-secici-dugme"
              onClick={() => ayGuncelle(ayDegistir(seciliAy, 1))}
            >
              Sonraki →
            </button>
          </div>
        </div>
      </section>

      <div className="butceler-ana-izgara">
        <section className="kart" aria-labelledby="butce-liste-baslik">
          <div className="islem-baslik-satiri">
            <h2 id="butce-liste-baslik">{seciliAy} Dönemi Bütçeleri</h2>
            {veriHazir && (
              <span className="rozet rozet-bilgi">
                {butceler.length} bütçe
              </span>
            )}
          </div>

          {(yuklemeHata || islemHata || bilgi) && (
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
              {bilgi && (
                <div className="basari-kutusu" role="status">
                  {bilgi}
                </div>
              )}
            </div>
          )}

          {yukleniyor || (!yuklemeHata && yuklenenAy !== seciliAy) ? (
            <Yukleniyor
              mesaj={`${seciliAy} dönemi bütçeleri ve harcamaları yükleniyor…`}
            />
          ) : yuklemeHata ? null : butceler.length === 0 ? (
            <div className="bos-durum-kutusu">
              <p>
                <strong>{seciliAy}</strong> dönemi için tanımlı gider bütçesi
                bulunmuyor.
              </p>
              <p className="bilgi">
                Yeni bir gider bütçesi eklemek için sağdaki formu
                kullanabilirsiniz.
              </p>
            </div>
          ) : (
            <ul className="butce-kart-listesi">
              {butceler.map((b) => {
                const asimVar = b.kalanKurus < 0;
                const onayAcik = onaylananSilmeId === b.id;
                const siliniyor = siliniyorId === b.id;

                return (
                  <li key={b.id} className="butce-satir-karti">
                    <div className="butce-satir-ust">
                      <div className="butce-satir-baslik-grup">
                        <strong>{b.kategoriAdi}</strong>
                        {b.kategoriArsivliMi && (
                          <span className="rozet rozet-uyari">
                            Arşivli (Salt-okunur)
                          </span>
                        )}
                      </div>
                      <span
                        className={`butce-kalan-metin ${
                          asimVar ? 'metin-tehlike' : 'bilgi'
                        }`}
                      >
                        {asimVar
                          ? `Aşım: ${tlBicimle(Math.abs(b.kalanKurus))}`
                          : `Kalan: ${tlBicimle(b.kalanKurus)}`}
                      </span>
                    </div>

                    <ButceCubugu
                      harcanan={b.harcananKurus}
                      sinir={b.sinirKurus}
                    />

                    {!b.kategoriArsivliMi && (
                      <div className="butce-satir-eylemler">
                        {onayAcik ? (
                          <div className="islem-satir-onay" role="group" aria-label="Silme onayı">
                            <span>Silinsin mi?</span>
                            <button
                              type="button"
                              className="dugme-tehlike dugme-kucuk"
                              disabled={siliniyorId !== null}
                              onClick={() => void silIslem(b.id)}
                            >
                              {siliniyor ? 'Siliniyor…' : 'Evet, Sil'}
                            </button>
                            <button
                              type="button"
                              className="dugme-ikincil dugme-kucuk"
                              disabled={siliniyorId !== null}
                              onClick={() => setOnaylananSilmeId(null)}
                            >
                              Vazgeç
                            </button>
                          </div>
                        ) : (
                          <div className="eylem-grubu">
                            <button
                              type="button"
                              className="dugme-ikincil dugme-kucuk"
                              disabled={siliniyorId !== null}
                              onClick={() => duzenlemeBaslat(b)}
                            >
                              Düzenle
                            </button>
                            <button
                              type="button"
                              className="dugme-tehlike dugme-kucuk"
                              disabled={siliniyorId !== null}
                              onClick={() => {
                                setIslemHata(null);
                                setBilgi(null);
                                setOnaylananSilmeId(b.id);
                              }}
                            >
                              Sil
                            </button>
                          </div>
                        )}
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        <section className="kart" aria-labelledby="butce-form-baslik">
          <div className="islem-baslik-satiri">
            <h2 id="butce-form-baslik">
              {duzenlenenButce ? 'Bütçe Sınırını Düzenle' : 'Yeni Gider Bütçesi'}
            </h2>
            <span className="rozet">{seciliAy}</span>
          </div>

          {duzenlenenButce && (
            <div className="hesap-duzenleme-bandi" role="status">
              <span>
                Düzenlenen: <strong>{duzenlenenButce.kategoriAdi}</strong> (
                {duzenlenenButce.ay})
              </span>
              <button
                type="button"
                className="dugme-ikincil dugme-kucuk"
                onClick={duzenlemeVazgec}
              >
                Vazgeç
              </button>
            </div>
          )}

          <form className="hesap-form-kutu" onSubmit={formGonder}>
            {duzenlenenButce === null && (
              <label className="islem-filtre-alan">
                <span>Gider Kategorisi</span>
                <select
                  aria-label="Gider kategorisi"
                  value={seciliKategoriId}
                  onChange={(e) => setSeciliKategoriId(e.target.value)}
                  disabled={gonderiliyor || yukleniyor || giderKategorileri.length === 0}
                  required
                >
                  <option value="">Gider kategorisi seçin</option>
                  {giderKategorileri.map((kat) => (
                    <option key={kat.id} value={kat.id}>
                      {kat.ad}
                    </option>
                  ))}
                </select>
              </label>
            )}

            {duzenlenenButce === null &&
              veriHazir &&
              giderKategorileri.length === 0 && (
                <p className="bilgi">
                  Aktif gider kategorisi bulunmuyor. Önce Kategoriler
                  ekranından bir gider kategorisi ekleyin.
                </p>
              )}

            <label className="islem-filtre-alan">
              <span>Aylık Bütçe Sınırı (TL)</span>
              <input
                type="text"
                inputMode="decimal"
                value={sinirMetin}
                onChange={(e) => setSinirMetin(e.target.value)}
                placeholder="Örn. 2500,00"
                disabled={gonderiliyor || yukleniyor}
                required
              />
            </label>

            <div className="eylem-grubu">
              <button
                type="submit"
                className="dugme-ana"
                disabled={
                  gonderiliyor ||
                  yukleniyor ||
                  (duzenlenenButce === null && giderKategorileri.length === 0)
                }
              >
                {gonderiliyor
                  ? 'Kaydediliyor…'
                  : duzenlenenButce !== null
                    ? 'Sınırı Güncelle'
                    : 'Bütçe Ekle'}
              </button>
              {duzenlenenButce !== null && (
                <button
                  type="button"
                  className="dugme-ikincil"
                  disabled={gonderiliyor}
                  onClick={duzenlemeVazgec}
                >
                  Vazgeç
                </button>
              )}
            </div>
          </form>
        </section>
      </div>

      {veriHazir && rapor && (
        <section className="kart" aria-labelledby="butce-rapor-baslik">
          <div className="islem-baslik-satiri">
            <div>
              <h2 id="butce-rapor-baslik">
                {rapor.ay} Dönemi Kategori Toplamları
              </h2>
              <p className="bilgi" style={{ margin: '0.25rem 0 0' }}>
                Aylık gelir, gider ve kredi faizi toplamları tek SQL toplama
                sorgusuyla hesaplanır.
              </p>
            </div>
          </div>

          <dl className="hesap-ozet-izgara butce-rapor-ozet">
            <div className="hesap-ozet-kutu">
              <dt>Toplam Gelir</dt>
              <dd className="metin-basari">
                {tlBicimle(rapor.toplamGelirKurus)}
              </dd>
            </div>
            <div className="hesap-ozet-kutu">
              <dt>Toplam Gider</dt>
              <dd className="metin-tehlike">
                {tlBicimle(rapor.toplamGiderKurus)}
              </dd>
            </div>
            <div className="hesap-ozet-kutu">
              <dt>Dönem Neti</dt>
              <dd className={rapor.netKurus < 0 ? 'metin-tehlike' : 'metin-basari'}>
                {tlBicimle(rapor.netKurus)}
              </dd>
            </div>
          </dl>

          {rapor.kategoriler.length === 0 ? (
            <div className="bos-durum-kutusu">
              <p>Bu dönemde henüz işlem kaydı bulunmuyor.</p>
            </div>
          ) : (
            <ul className="liste-kutusu">
              {rapor.kategoriler.map((k, idx) => {
                const rozet = turRozetBilgisi(k.tur);
                return (
                  <li
                    key={`${k.kategoriId ?? 'silinmis'}-${k.tur}-${k.kategoriAdi}-${idx}`}
                    className="liste-ogesi butce-rapor-satiri"
                  >
                    <span className="butce-satir-baslik-grup">
                      <strong
                        className={
                          k.kategoriSilindiMi ? 'rozet rozet-uyari' : ''
                        }
                      >
                        {k.kategoriAdi}
                      </strong>
                      <span className={`rozet ${rozet.sinif}`}>
                        {rozet.etiket}
                      </span>
                    </span>
                    <strong className="butce-rapor-tutar">
                      {tlBicimle(k.toplamKurus)}
                    </strong>
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      )}
    </div>
  );
}
