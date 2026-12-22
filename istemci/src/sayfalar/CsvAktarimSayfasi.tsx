import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { Link } from 'react-router';
import { csvIceAktar, csvOnizle } from '../api/csvAktarim.ts';
import { hesaplariGetir } from '../api/hesaplar.ts';
import { ApiHatasi } from '../api/istemci.ts';
import { kategorileriGetir } from '../api/kategoriler.ts';
import { HataMesaji } from '../bilesenler/HataMesaji.tsx';
import { Yukleniyor } from '../bilesenler/Yukleniyor.tsx';
import { useOturum } from '../hooks/useOturum.ts';
import type {
  CsvAktarimSatirGirdi,
  CsvIceAktarYaniti,
  CsvOnizlemeSatiri,
  CsvOnizlemeYaniti,
  Hesap,
  Kategori,
} from '../tipler.ts';
import {
  csvBasliklariOku,
  secilebilirSatirNolari,
  varsayilanSutunEslestirmeOner,
} from '../yardimcilar/csvYardimcilari.ts';
import { tlBicimle } from '../yardimcilar/paraFormat.ts';

const AZAMI_CSV_BOYUTU_BAYT = 2 * 1024 * 1024;

function hesapTuruEtiketi(tur: Hesap['tur']): string {
  if (tur === 'nakit') return 'Nakit';
  if (tur === 'banka') return 'Banka';
  return 'Kredi Kartı';
}

function islemTuruEtiketi(tur: CsvOnizlemeSatiri['tur'], hamTur: string): string {
  if (tur === 'gelir') return 'Gelir';
  if (tur === 'gider') return 'Gider';
  return hamTur || '-';
}

function durumEtiketi(durum: CsvOnizlemeSatiri['durum']): string {
  if (durum === 'aktarilabilir') return 'Aktarılabilir';
  if (durum === 'supheli_tekrar') return 'Şüpheli Tekrar';
  return 'Hatalı';
}

function durumSinifi(durum: CsvOnizlemeSatiri['durum']): string {
  if (durum === 'aktarilabilir') return 'rozet rozet-basari';
  if (durum === 'supheli_tekrar') return 'rozet rozet-uyari';
  return 'rozet rozet-tehlike';
}

export function CsvAktarimSayfasi() {
  const { token } = useOturum();

  const [hesaplar, setHesaplar] = useState<Hesap[]>([]);
  const [kategoriler, setKategoriler] = useState<Kategori[]>([]);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [hata, setHata] = useState<string | null>(null);

  const [dosya, setDosya] = useState<File | null>(null);
  const [dosyaMetni, setDosyaMetni] = useState('');
  const [ayirici, setAyirici] = useState<',' | ';' | '\t'>(',');
  const [basliklar, setBasliklar] = useState<string[]>([]);

  const [hesapId, setHesapId] = useState('');
  const [tarihSutunu, setTarihSutunu] = useState('');
  const [tutarSutunu, setTutarSutunu] = useState('');
  const [aciklamaSutunu, setAciklamaSutunu] = useState('');
  const [turSutunu, setTurSutunu] = useState('');
  const [kategoriSutunu, setKategoriSutunu] = useState('');
  const [varsayilanGiderId, setVarsayilanGiderId] = useState('');
  const [varsayilanGelirId, setVarsayilanGelirId] = useState('');

  const [onizlemeYukleniyor, setOnizlemeYukleniyor] = useState(false);
  const [onizleme, setOnizleme] = useState<CsvOnizlemeYaniti | null>(null);
  const [seciliSatirlar, setSeciliSatirlar] = useState<Set<number>>(new Set());
  const [duzenliKategoriler, setDuzenliKategoriler] = useState<
    Record<number, number>
  >({});
  const [duzenliAciklamalar, setDuzenliAciklamalar] = useState<
    Record<number, string>
  >({});
  const [kayitYukleniyor, setKayitYukleniyor] = useState(false);
  const [sonuc, setSonuc] = useState<CsvIceAktarYaniti | null>(null);

  useEffect(() => {
    if (!token) return;
    const denetleyici = new AbortController();
    setYukleniyor(true);
    Promise.all([
      hesaplariGetir(token, 'aktif', denetleyici.signal),
      kategorileriGetir(token, 'aktif', undefined, denetleyici.signal),
    ])
      .then(([hesapListesi, kategoriListesi]) => {
        setHesaplar(hesapListesi);
        setKategoriler(kategoriListesi);
        if (hesapListesi.length > 0) {
          setHesapId((onceki) => onceki || String(hesapListesi[0].id));
        }
        const ilkGider = kategoriListesi.find((k) => k.tur === 'gider');
        const ilkGelir = kategoriListesi.find((k) => k.tur === 'gelir');
        if (ilkGider) {
          setVarsayilanGiderId((onceki) => onceki || String(ilkGider.id));
        }
        if (ilkGelir) {
          setVarsayilanGelirId((onceki) => onceki || String(ilkGelir.id));
        }
        setHata(null);
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setHata(
          err instanceof ApiHatasi
            ? err.message
            : 'Hesap ve kategori verileri yüklenemedi.',
        );
      })
      .finally(() => setYukleniyor(false));

    return () => denetleyici.abort();
  }, [token]);

  const seciliHesap = useMemo(
    () => hesaplar.find((h) => String(h.id) === hesapId) ?? null,
    [hesapId, hesaplar],
  );
  const giderKategorileri = useMemo(
    () => kategoriler.filter((k) => k.tur === 'gider'),
    [kategoriler],
  );
  const gelirKategorileri = useMemo(
    () => kategoriler.filter((k) => k.tur === 'gelir'),
    [kategoriler],
  );

  function baslikVeOneriGuncelle(
    metin: string,
    secilenAyirici?: ',' | ';' | '\t',
  ) {
    const { ayirici: tespitEdilen, basliklar: okunanBasliklar } =
      csvBasliklariOku(metin, secilenAyirici);
    setAyirici(tespitEdilen);
    setBasliklar(okunanBasliklar);
    const oneri = varsayilanSutunEslestirmeOner(okunanBasliklar);
    setTarihSutunu(oneri.tarihSutunu);
    setTutarSutunu(oneri.tutarSutunu);
    setAciklamaSutunu(oneri.aciklamaSutunu);
    setTurSutunu(oneri.turSutunu);
    setKategoriSutunu(oneri.kategoriSutunu);
  }

  async function dosyaSecildi(yeniDosya: File | null) {
    setDosya(yeniDosya);
    setOnizleme(null);
    setSonuc(null);
    setHata(null);
    if (!yeniDosya) {
      setDosyaMetni('');
      setBasliklar([]);
      return;
    }
    if (yeniDosya.size > AZAMI_CSV_BOYUTU_BAYT) {
      setDosya(null);
      setDosyaMetni('');
      setBasliklar([]);
      setHata('CSV dosyası en fazla 2 MB olabilir.');
      return;
    }
    const icerik = await yeniDosya.text();
    setDosyaMetni(icerik);
    baslikVeOneriGuncelle(icerik);
  }

  function ayiriciDegistir(yeniAyirici: ',' | ';' | '\t') {
    setAyirici(yeniAyirici);
    setOnizleme(null);
    if (dosyaMetni) {
      baslikVeOneriGuncelle(dosyaMetni, yeniAyirici);
    }
  }

  async function onizlemeGonder(e: FormEvent) {
    e.preventDefault();
    if (!token || !dosya || !hesapId || onizlemeYukleniyor) return;
    setHata(null);
    setSonuc(null);
    setOnizlemeYukleniyor(true);
    try {
      const yanit = await csvOnizle(
        {
          dosya,
          hesapId: Number(hesapId),
          tarihSutunu,
          tutarSutunu,
          aciklamaSutunu,
          turSutunu: turSutunu || undefined,
          kategoriSutunu: kategoriSutunu || undefined,
          ayirici,
          varsayilanGiderKategoriId: varsayilanGiderId
            ? Number(varsayilanGiderId)
            : undefined,
          varsayilanGelirKategoriId:
            seciliHesap?.tur !== 'kredi' && varsayilanGelirId
              ? Number(varsayilanGelirId)
              : undefined,
        },
        token,
      );
      setOnizleme(yanit);
      setSeciliSatirlar(new Set(secilebilirSatirNolari(yanit.satirlar)));
      const baslangicKat: Record<number, number> = {};
      const baslangicAciklama: Record<number, string> = {};
      for (const satir of yanit.satirlar) {
        if (satir.kategoriId !== null) {
          baslangicKat[satir.satirNo] = satir.kategoriId;
        }
        baslangicAciklama[satir.satirNo] = satir.aciklama;
      }
      setDuzenliKategoriler(baslangicKat);
      setDuzenliAciklamalar(baslangicAciklama);
    } catch (err: unknown) {
      setHata(err instanceof ApiHatasi ? err.message : 'CSV önizlenemedi.');
      setOnizleme(null);
    } finally {
      setOnizlemeYukleniyor(false);
    }
  }

  function satirSecimDegistir(satirNo: number) {
    setSeciliSatirlar((onceki) => {
      const yeni = new Set(onceki);
      if (yeni.has(satirNo)) {
        yeni.delete(satirNo);
      } else {
        yeni.add(satirNo);
      }
      return yeni;
    });
  }

  async function secilenleriAktar() {
    if (!token || !onizleme || kayitYukleniyor) return;
    const secilenGirdiler: CsvAktarimSatirGirdi[] = [];

    for (const satir of onizleme.satirlar) {
      if (!satir.secilebilirMi || !seciliSatirlar.has(satir.satirNo)) {
        continue;
      }
      const katId = duzenliKategoriler[satir.satirNo] ?? satir.kategoriId;
      if (
        !satir.tarih ||
        !satir.tur ||
        !satir.tutarKurus ||
        !katId
      ) {
        setHata(`Satır ${satir.satirNo} için zorunlu alan eksik.`);
        return;
      }
      secilenGirdiler.push({
        satirNo: satir.satirNo,
        tarih: satir.tarih,
        tur: satir.tur,
        tutarKurus: satir.tutarKurus,
        kategoriId: katId,
        aciklama: duzenliAciklamalar[satir.satirNo] ?? satir.aciklama,
      });
    }

    if (secilenGirdiler.length === 0) {
      setHata('İçe aktarmak için en az bir aktarılabilir satır seçin.');
      return;
    }

    setHata(null);
    setKayitYukleniyor(true);
    try {
      const aktarimSonuc = await csvIceAktar(
        onizleme.hesapId,
        secilenGirdiler,
        token,
      );
      setSonuc(aktarimSonuc);
      setOnizleme(null);
      setSeciliSatirlar(new Set());
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi
          ? err.message
          : 'CSV aktarımı sırasında hata oluştu; hiçbir satır kaydedilmedi.',
      );
    } finally {
      setKayitYukleniyor(false);
    }
  }

  if (yukleniyor) {
    return (
      <section className="kart">
        <Yukleniyor mesaj="CSV içe aktarma hazırlığı yapılıyor…" />
      </section>
    );
  }

  return (
    <div className="sayfa-izgarasi">
      <section className="kart">
        <div className="sekme-satiri">
          <div>
            <h1>Banka Ekstresi CSV İçe Aktarma</h1>
            <p className="bilgi">
              CSV dosyanızın sütunlarını eşleştirip önizleyin. Şüpheli tekrarlar
              ve hatalı satırlar işaretlenir ancak seçilemez; yalnızca
              onayladığınız geçerli satırlar tek işlem bütünlüğünde (hata
              hâlinde tümü geri alınacak biçimde) kaydedilir. En fazla 2 MB
              dosya yükleyebilirsiniz.
            </p>
          </div>
          <Link to="/islemler" className="dugme-ikincil">
            İşlemlere Dön
          </Link>
        </div>

        <HataMesaji mesaj={hata} />
        {sonuc && (
          <div className="basari-kutusu" role="status">
            <strong>{sonuc.mesaj}</strong>{' '}
            <Link to="/islemler">İşlem listesini görüntüle</Link>
          </div>
        )}

        <form onSubmit={onizlemeGonder} className="form-duzeni">
          <div className="form-satiri">
            <label className="form-alani">
              <span>CSV Dosyası</span>
              <input
                type="file"
                accept=".csv,text/csv"
                onChange={(e) => void dosyaSecildi(e.target.files?.[0] ?? null)}
                required
              />
            </label>

            <label className="form-alani">
              <span>Ayırıcı</span>
              <select
                value={ayirici}
                onChange={(e) =>
                  ayiriciDegistir(e.target.value as ',' | ';' | '\t')
                }
              >
                <option value=",">Virgül (,)</option>
                <option value=";">Noktalı Virgül (;)</option>
                <option value={'\t'}>Sekme (TAB)</option>
              </select>
            </label>

            <label className="form-alani">
              <span>Hedef Aktif Hesap</span>
              <select
                value={hesapId}
                onChange={(e) => {
                  setHesapId(e.target.value);
                  setOnizleme(null);
                }}
                required
              >
                {hesaplar.map((h) => (
                  <option key={h.id} value={h.id}>
                    {h.ad} ({hesapTuruEtiketi(h.tur)})
                  </option>
                ))}
              </select>
            </label>
          </div>

          {basliklar.length > 0 && (
            <>
              <div className="form-satiri">
                <label className="form-alani">
                  <span>Tarih Sütunu</span>
                  <select
                    value={tarihSutunu}
                    onChange={(e) => setTarihSutunu(e.target.value)}
                    required
                  >
                    {basliklar.map((b) => (
                      <option key={b} value={b}>
                        {b}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="form-alani">
                  <span>Tutar Sütunu</span>
                  <select
                    value={tutarSutunu}
                    onChange={(e) => setTutarSutunu(e.target.value)}
                    required
                  >
                    {basliklar.map((b) => (
                      <option key={b} value={b}>
                        {b}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="form-alani">
                  <span>Açıklama Sütunu</span>
                  <select
                    value={aciklamaSutunu}
                    onChange={(e) => setAciklamaSutunu(e.target.value)}
                    required
                  >
                    {basliklar.map((b) => (
                      <option key={b} value={b}>
                        {b}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="form-alani">
                  <span>Tür Sütunu (Opsiyonel)</span>
                  <select
                    value={turSutunu}
                    onChange={(e) => setTurSutunu(e.target.value)}
                  >
                    <option value="">Otomatik (Tutar işaretine göre)</option>
                    {basliklar.map((b) => (
                      <option key={b} value={b}>
                        {b}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="form-alani">
                  <span>Kategori Sütunu (Opsiyonel)</span>
                  <select
                    value={kategoriSutunu}
                    onChange={(e) => setKategoriSutunu(e.target.value)}
                  >
                    <option value="">Varsayılan kategorileri kullan</option>
                    {basliklar.map((b) => (
                      <option key={b} value={b}>
                        {b}
                      </option>
                    ))}
                  </select>
                </label>
              </div>

              <div className="form-satiri">
                <label className="form-alani">
                  <span>Varsayılan Gider Kategorisi</span>
                  <select
                    value={varsayilanGiderId}
                    onChange={(e) => setVarsayilanGiderId(e.target.value)}
                  >
                    <option value="">Seçilmedi</option>
                    {giderKategorileri.map((k) => (
                      <option key={k.id} value={k.id}>
                        {k.ad}
                      </option>
                    ))}
                  </select>
                </label>

                {seciliHesap?.tur !== 'kredi' && (
                  <label className="form-alani">
                    <span>Varsayılan Gelir Kategorisi</span>
                    <select
                      value={varsayilanGelirId}
                      onChange={(e) => setVarsayilanGelirId(e.target.value)}
                    >
                      <option value="">Seçilmedi</option>
                      {gelirKategorileri.map((k) => (
                        <option key={k.id} value={k.id}>
                          {k.ad}
                        </option>
                      ))}
                    </select>
                  </label>
                )}
              </div>

              {seciliHesap?.tur === 'kredi' && !turSutunu && (
                <div className="bilgi-kutusu">
                  Kredi kartı ekstresinde tür sütunu seçilmediğinde pozitif
                  tutarlar <strong>gider (harcama)</strong> olarak yorumlanır;
                  negatif veya iade satırları hatalı sayılır.
                </div>
              )}

              <div>
                <button
                  type="submit"
                  className="dugme-ana"
                  disabled={onizlemeYukleniyor || hesaplar.length === 0}
                >
                  {onizlemeYukleniyor
                    ? 'Önizleniyor…'
                    : 'Önizle ve Satırları Doğrula'}
                </button>
              </div>
            </>
          )}
        </form>
      </section>

      {onizleme && (
        <section className="kart">
          <div className="sekme-satiri">
            <div>
              <h2>
                Önizleme — {onizleme.hesapAdi} ({onizleme.toplamSatir} satır)
              </h2>
              <div className="eylem-grubu" style={{ marginTop: '0.45rem' }}>
                <span className="rozet rozet-basari">
                  Aktarılabilir: {onizleme.aktarilabilirSayisi}
                </span>
                <span className="rozet rozet-uyari">
                  Şüpheli Tekrar: {onizleme.supheliTekrarSayisi}
                </span>
                <span className="rozet rozet-tehlike">
                  Hatalı: {onizleme.hataliSayisi}
                </span>
              </div>
            </div>
            <button
              type="button"
              className="dugme-ana"
              disabled={kayitYukleniyor || seciliSatirlar.size === 0}
              onClick={() => void secilenleriAktar()}
            >
              {kayitYukleniyor
                ? 'Kaydediliyor…'
                : `Seçilen ${seciliSatirlar.size} Satırı İçe Aktar`}
            </button>
          </div>

          {onizleme.bilgiNotu && (
            <div className="bilgi-kutusu" style={{ marginBottom: '0.85rem' }}>
              {onizleme.bilgiNotu}
            </div>
          )}

          <div className="tablo-kapsayici">
            <table className="rapor-tablo">
              <thead>
                <tr>
                  <th>Seç</th>
                  <th>#</th>
                  <th>Durum</th>
                  <th>Tarih</th>
                  <th>Tür</th>
                  <th>Tutar</th>
                  <th>Kategori</th>
                  <th>Açıklama</th>
                  <th>Doğrulama Notu</th>
                </tr>
              </thead>
              <tbody>
                {onizleme.satirlar.map((satir) => {
                  const kategoriListesi =
                    satir.tur === 'gelir'
                      ? gelirKategorileri
                      : giderKategorileri;
                  return (
                    <tr key={satir.satirNo}>
                      <td>
                        <input
                          type="checkbox"
                          aria-label={`Satır ${satir.satirNo} seç`}
                          disabled={!satir.secilebilirMi}
                          checked={
                            satir.secilebilirMi &&
                            seciliSatirlar.has(satir.satirNo)
                          }
                          onChange={() => satirSecimDegistir(satir.satirNo)}
                        />
                      </td>
                      <td>{satir.satirNo}</td>
                      <td>
                        <span className={durumSinifi(satir.durum)}>
                          {durumEtiketi(satir.durum)}
                        </span>
                      </td>
                      <td>{satir.tarih ?? satir.hamTarih}</td>
                      <td>{islemTuruEtiketi(satir.tur, satir.hamTur)}</td>
                      <td>
                        {satir.tutarKurus !== null
                          ? tlBicimle(satir.tutarKurus)
                          : satir.hamTutar}
                      </td>
                      <td>
                        {satir.secilebilirMi ? (
                          <select
                            aria-label={`Satır ${satir.satirNo} kategori`}
                            value={
                              duzenliKategoriler[satir.satirNo] ??
                              satir.kategoriId ??
                              ''
                            }
                            onChange={(e) =>
                              setDuzenliKategoriler((onceki) => ({
                                ...onceki,
                                [satir.satirNo]: Number(e.target.value),
                              }))
                            }
                          >
                            {kategoriListesi.map((k) => (
                              <option key={k.id} value={k.id}>
                                {k.ad}
                              </option>
                            ))}
                          </select>
                        ) : (
                          satir.kategoriAdi ?? (satir.hamKategori || '-')
                        )}
                      </td>
                      <td>
                        {satir.secilebilirMi ? (
                          <input
                            type="text"
                            maxLength={255}
                            value={
                              duzenliAciklamalar[satir.satirNo] ??
                              satir.aciklama
                            }
                            onChange={(e) =>
                              setDuzenliAciklamalar((onceki) => ({
                                ...onceki,
                                [satir.satirNo]: e.target.value,
                              }))
                            }
                          />
                        ) : (
                          satir.aciklama
                        )}
                      </td>
                      <td>
                        {satir.nedenler.length > 0
                          ? satir.nedenler.join('; ')
                          : 'Aktarıma hazır'}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
