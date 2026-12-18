import { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router';
import { hesaplariGetir } from '../api/hesaplar.ts';
import { islemleriGetir } from '../api/islemler.ts';
import { ApiHatasi } from '../api/istemci.ts';
import {
  krediEkstreleriniGetir,
  krediEkstresiDetayGetir,
  krediEkstresiFaizUygula,
  krediEkstresiGuncelle,
  krediEkstresiOde,
  krediEkstresiOlustur,
} from '../api/kredi.ts';
import { HataMesaji } from '../bilesenler/HataMesaji.tsx';
import { KrediEkstreFormu } from '../bilesenler/KrediEkstreFormu.tsx';
import { KrediOdemeFormu } from '../bilesenler/KrediOdemeFormu.tsx';
import { Yukleniyor } from '../bilesenler/Yukleniyor.tsx';
import { useOturum } from '../hooks/useOturum.ts';
import type {
  Hesap,
  Islem,
  KrediEkstre,
  KrediEkstreDetay,
  OdemeTipi,
} from '../tipler.ts';
import { bpYuzdeBicimle, tlBicimle } from '../yardimcilar/paraFormat.ts';

export function KrediKartlariSayfasi() {
  const { token } = useOturum();
  const [aramaParametreleri, setAramaParametreleri] = useSearchParams();

  const [hesaplar, setHesaplar] = useState<Hesap[]>([]);
  const [ekstreler, setEkstreler] = useState<KrediEkstre[]>([]);
  const [kartHarcamalari, setKartHarcamalari] = useState<Islem[]>([]);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [gonderiliyor, setGonderiliyor] = useState(false);
  const [hata, setHata] = useState<string | null>(null);
  const [bilgiMesaji, setBilgiMesaji] = useState<string | null>(null);
  const [uyariMesaji, setUyariMesaji] = useState<string | null>(null);

  const [duzenlenenEkstre, setDuzenlenenEkstre] = useState<KrediEkstre | null>(
    null,
  );
  const [odemeEkstresi, setOdemeEkstresi] = useState<KrediEkstre | null>(null);
  const [detay, setDetay] = useState<KrediEkstreDetay | null>(null);

  const krediKartlari = hesaplar.filter((h) => h.tur === 'kredi');
  const odemeHesaplari = hesaplar.filter(
    (h) => h.tur === 'nakit' || h.tur === 'banka',
  );

  const urlHesapId = aramaParametreleri.get('hesapId');
  const seciliKart =
    krediKartlari.find((k) => String(k.id) === urlHesapId) ??
    krediKartlari[0] ??
    null;

  const verileriYukle = useCallback(
    async (signal?: AbortSignal) => {
      if (!token) return;
      setYukleniyor(true);
      try {
        const aktifHesaplar = await hesaplariGetir(token, 'aktif', signal);
        setHesaplar(aktifHesaplar);
        const aktifKartlar = aktifHesaplar.filter((h) => h.tur === 'kredi');
        const hedefKart =
          aktifKartlar.find((k) => String(k.id) === urlHesapId) ??
          aktifKartlar[0] ??
          null;

        if (hedefKart) {
          const [ekstreVeri, islemSayfa] = await Promise.all([
            krediEkstreleriniGetir(token, hedefKart.id, signal),
            islemleriGetir(
              { hesapId: String(hedefKart.id), boyut: 20, sayfa: 1 },
              token,
              signal,
            ),
          ]);
          setEkstreler(ekstreVeri);
          setKartHarcamalari(islemSayfa.kayitlar);
        } else {
          setEkstreler([]);
          setKartHarcamalari([]);
        }
        setHata(null);
      } catch (err: unknown) {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setHata(
          err instanceof ApiHatasi
            ? err.message
            : 'Kredi kartı bilgileri yüklenemedi.',
        );
      } finally {
        setYukleniyor(false);
      }
    },
    [token, urlHesapId],
  );

  useEffect(() => {
    const denetleyici = new AbortController();
    void verileriYukle(denetleyici.signal);
    return () => denetleyici.abort();
  }, [verileriYukle]);

  async function ekstreKaydetIslem(veri: {
    krediHesapId: number;
    donem: string;
    ekstreBorcuKurus: number;
    asgariOdemeKurus: number;
    sonOdemeTarihi: string;
    aylikFaizOraniBp: number;
  }) {
    if (!token) return;
    setHata(null);
    setBilgiMesaji(null);
    setUyariMesaji(null);
    setGonderiliyor(true);
    try {
      if (duzenlenenEkstre) {
        await krediEkstresiGuncelle(
          duzenlenenEkstre.id,
          {
            ekstreBorcuKurus: veri.ekstreBorcuKurus,
            asgariOdemeKurus: veri.asgariOdemeKurus,
            sonOdemeTarihi: veri.sonOdemeTarihi,
            aylikFaizOraniBp: veri.aylikFaizOraniBp,
          },
          token,
        );
        setBilgiMesaji('Kredi kartı ekstresi güncellendi.');
        setDuzenlenenEkstre(null);
      } else {
        await krediEkstresiOlustur(veri, token);
        setBilgiMesaji(
          'Yeni kredi kartı ekstresi kaydedildi (varsa önceki açık dönem kendi oranıyla devredildi).',
        );
      }
      await verileriYukle();
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi ? err.message : 'Ekstre kaydedilemedi.',
      );
    } finally {
      setGonderiliyor(false);
    }
  }

  async function odemeIslem(veri: {
    odemeHesapId: number;
    odemeTipi: OdemeTipi;
    tutarKurus: number | null;
    tarih: string;
    aciklama: string;
  }) {
    if (!token || !odemeEkstresi) return;
    setHata(null);
    setBilgiMesaji(null);
    setUyariMesaji(null);
    setGonderiliyor(true);
    try {
      const yanit = await krediEkstresiOde(odemeEkstresi.id, veri, token);
      setBilgiMesaji(
        `${tlBicimle(yanit.odenenTutarKurus)} tutarındaki ödeme kaydedildi. Kalan ekstre borcu: ${tlBicimle(yanit.ekstre.kalanEkstreBorcuKurus)}.`,
      );
      if (yanit.asgariAltiUyari && yanit.uyariMesaji) {
        setUyariMesaji(yanit.uyariMesaji);
      }
      setOdemeEkstresi(null);
      await verileriYukle();
      if (detay?.ekstre.id === yanit.ekstre.id) {
        const tazeDetay = await krediEkstresiDetayGetir(yanit.ekstre.id, token);
        setDetay(tazeDetay);
      }
    } catch (err: unknown) {
      setHata(err instanceof ApiHatasi ? err.message : 'Ödeme yapılamadı.');
    } finally {
      setGonderiliyor(false);
    }
  }

  async function faizDevirIslem(ekstreId: number) {
    if (!token) return;
    setHata(null);
    setBilgiMesaji(null);
    setUyariMesaji(null);
    try {
      const yanit = await krediEkstresiFaizUygula(ekstreId, token);
      setBilgiMesaji(yanit.mesaj);
      await verileriYukle();
      if (detay?.ekstre.id === ekstreId) {
        const tazeDetay = await krediEkstresiDetayGetir(ekstreId, token);
        setDetay(tazeDetay);
      }
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi ? err.message : 'Faiz devri uygulanamadı.',
      );
    }
  }

  async function detayAcIslem(ekstreId: number) {
    if (!token) return;
    setHata(null);
    try {
      const veri = await krediEkstresiDetayGetir(ekstreId, token);
      setDetay(veri);
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi
          ? err.message
          : 'Ekstre hareketleri alınamadı.',
      );
    }
  }

  if (yukleniyor) {
    return (
      <section className="kart">
        <Yukleniyor mesaj="Kredi kartı ve ekstre bilgileri yükleniyor…" />
      </section>
    );
  }

  return (
    <div className="sayfa-izgarasi">
      <section className="kart">
        <div className="sekme-satiri">
          <div>
            <h1>Kredi Kartları ve Ekstre Ödeme</h1>
            <p className="bilgi">
              Ekstre borcunu, asgari ödemeyi ve aylık faiz oranını elle girin;
              nakit veya banka hesabınızdan ödeme yapın. Kart ödemeleri gider
              raporunda ikinci kez sayılmaz; dönem devir faizleri{' '}
              <strong>&quot;Kredi Faizi&quot;</strong> kalemi olarak ayrı
              gösterilir.
            </p>
          </div>
          {krediKartlari.length > 0 && (
            <label className="form-alani">
              Kredi Kartı Seçimi
              <select
                aria-label="Kredi Kartı Seçimi"
                value={seciliKart ? String(seciliKart.id) : ''}
                onChange={(e) => {
                  setDuzenlenenEkstre(null);
                  setOdemeEkstresi(null);
                  setDetay(null);
                  setAramaParametreleri({ hesapId: e.target.value });
                }}
              >
                {krediKartlari.map((kart) => (
                  <option key={kart.id} value={kart.id}>
                    {kart.ad}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>

        {krediKartlari.length === 0 ? (
          <p className="bilgi">
            Henüz aktif bir kredi kartı hesabınız yok.{' '}
            <Link to="/hesaplar">Hesaplar</Link> sayfasından kredi kartı
            ekleyebilirsiniz.
          </p>
        ) : (
          seciliKart && (
            <dl className="durum-listesi">
              <div>
                <dt>Güncel Toplam Kart Borcu</dt>
                <dd className={seciliKart.borcKurus > 0 ? 'metin-tehlike' : ''}>
                  {tlBicimle(seciliKart.borcKurus)}
                </dd>
              </div>
              <div>
                <dt>Kredi Limiti</dt>
                <dd>
                  {seciliKart.krediLimitiKurus !== null
                    ? tlBicimle(seciliKart.krediLimitiKurus)
                    : 'Tanımlanmadı'}
                </dd>
              </div>
              <div>
                <dt>Limit Kullanım Oranı</dt>
                <dd>
                  {seciliKart.krediKullanimYuzdesi !== null
                    ? `%${seciliKart.krediKullanimYuzdesi}`
                    : '—'}
                </dd>
              </div>
            </dl>
          )
        )}
      </section>

      {seciliKart && (
        <>
          <section className="kart">
            <h2>
              {duzenlenenEkstre
                ? `Ekstre Düzenle (${duzenlenenEkstre.donem})`
                : 'Yeni Kredi Kartı Ekstresi Gir'}
            </h2>
            <HataMesaji mesaj={hata} />
            {bilgiMesaji && <p className="basari-kutusu">{bilgiMesaji}</p>}
            {uyariMesaji && <div className="onay-kutusu">{uyariMesaji}</div>}

            <KrediEkstreFormu
              krediKartlari={krediKartlari}
              seciliKartId={seciliKart.id}
              sonDevredenBorcKurus={
                ekstreler.find((e) => !duzenlenenEkstre || e.donem < duzenlenenEkstre.donem)
                  ?.devredenBorcKurus ?? 0
              }
              duzenlenen={duzenlenenEkstre}
              gonderiliyor={gonderiliyor}
              onKaydet={ekstreKaydetIslem}
              onIptal={() => setDuzenlenenEkstre(null)}
            />
          </section>

          {odemeEkstresi && (
            <section className="kart">
              <h2>Ekstre Ödemesi Yap — {odemeEkstresi.donem}</h2>
              <KrediOdemeFormu
                ekstre={odemeEkstresi}
                odemeHesaplari={odemeHesaplari}
                gonderiliyor={gonderiliyor}
                onOde={odemeIslem}
                onKapat={() => setOdemeEkstresi(null)}
              />
            </section>
          )}

          <section className="kart">
            <h2>Dönem Ekstreleri ({seciliKart.ad})</h2>
            {ekstreler.length === 0 ? (
              <p className="bilgi">
                Bu kart için henüz ekstre girilmemiş. Yukarıdaki formdan dönem
                ekstrenizi ekleyebilirsiniz.
              </p>
            ) : (
              <ul className="liste-kutusu">
                {ekstreler.map((ekstre) => (
                  <li key={ekstre.id} className="liste-ogesi">
                    <div>
                      <div>
                        <strong>{ekstre.donem}</strong> · Son Ödeme:{' '}
                        <span>{ekstre.sonOdemeTarihi}</span> · Oran:{' '}
                        <span>{bpYuzdeBicimle(ekstre.aylikFaizOraniBp)}</span>
                        {ekstre.tamamenOdendiMi && (
                          <span className="rozet">Tamamen Ödendi</span>
                        )}
                        {ekstre.asgariAltiUyari && (
                          <span className="rozet rozet-uyari">
                            Asgari Ödeme Altında
                          </span>
                        )}
                        {ekstre.faizUygulandiMi && (
                          <span className="rozet rozet-tehlike">
                            Dönem Devretti
                          </span>
                        )}
                      </div>
                      <div className="bilgi">
                        Ekstre: {tlBicimle(ekstre.ekstreBorcuKurus)} | Asgari:{' '}
                        {tlBicimle(ekstre.asgariOdemeKurus)} | Ödenen:{' '}
                        {tlBicimle(ekstre.odenenKurus)} | Kalan:{' '}
                        {tlBicimle(ekstre.kalanEkstreBorcuKurus)}
                        {ekstre.faizUygulandiMi &&
                          ` | Uygulanan Faiz: ${tlBicimle(ekstre.uygulananFaizKurus)} | Devreden Borç: ${tlBicimle(ekstre.devredenBorcKurus)}`}
                      </div>
                    </div>

                    <div className="eylem-grubu">
                      {!ekstre.faizUygulandiMi && !ekstre.tamamenOdendiMi && (
                        <button
                          type="button"
                          className="dugme-ana"
                          onClick={() => {
                            setOdemeEkstresi(ekstre);
                            setHata(null);
                          }}
                        >
                          Ödeme Yap
                        </button>
                      )}
                      {!ekstre.faizUygulandiMi && (
                        <button
                          type="button"
                          className="dugme-ikincil"
                          onClick={() => void faizDevirIslem(ekstre.id)}
                        >
                          Dönemi Devret (Faiz)
                        </button>
                      )}
                      <button
                        type="button"
                        className="dugme-ikincil"
                        onClick={() => setDuzenlenenEkstre(ekstre)}
                      >
                        Düzenle
                      </button>
                      <button
                        type="button"
                        className="dugme-ikincil"
                        onClick={() => void detayAcIslem(ekstre.id)}
                      >
                        Hareketler
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>

          {detay && (
            <section className="kart">
              <div className="sekme-satiri">
                <h2>{detay.ekstre.donem} Dönemi Ödeme & Faiz Hareketleri</h2>
                <button
                  type="button"
                  className="dugme-ikincil"
                  onClick={() => setDetay(null)}
                >
                  Kapat
                </button>
              </div>
              {detay.hareketler.length === 0 ? (
                <p className="bilgi">
                  Bu ekstre dönemine bağlı henüz ödeme veya faiz kaydı yok.
                </p>
              ) : (
                <ul className="liste-kutusu">
                  {detay.hareketler.map((h) => (
                    <li key={h.id} className="liste-ogesi">
                      <div>
                        <strong>{h.tarih}</strong> ·{' '}
                        <span className="rozet">{h.kategoriAdi}</span>
                        {h.asgariAltiUyari && (
                          <span className="rozet rozet-uyari">Asgari Altı</span>
                        )}
                        <span className="bilgi">
                          {' '}
                          — {h.hesapAdi} ({h.aciklama})
                        </span>
                      </div>
                      <strong
                        className={
                          h.tur === 'kredi_faizi'
                            ? 'metin-tehlike'
                            : 'metin-basari'
                        }
                      >
                        {tlBicimle(h.tutarKurus)}
                      </strong>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          )}

          <section className="kart">
            <div className="sekme-satiri">
              <h2>Son Kart Hareketleri ({seciliKart.ad})</h2>
              <Link
                to={`/islemler?hesapId=${seciliKart.id}`}
                className="dugme-ikincil baglanti-ikincil"
              >
                Tüm İşlemlerde Aç
              </Link>
            </div>
            {kartHarcamalari.length === 0 ? (
              <p className="bilgi">
                Bu karta ait henüz harcama, ödeme veya faiz kaydı yok.
              </p>
            ) : (
              <ul className="liste-kutusu">
                {kartHarcamalari.map((islem) => (
                  <li key={islem.id} className="liste-ogesi">
                    <div>
                      <strong>{islem.tarih}</strong> ·{' '}
                      <span className="rozet">{islem.kategoriAdi}</span>
                      <span className="rozet">{islem.tur}</span>
                      {islem.asgariAltiUyari && (
                        <span className="rozet rozet-uyari">Asgari Altı</span>
                      )}
                      <span className="bilgi">
                        {' '}
                        — {islem.aciklama || 'Açıklama yok'}
                      </span>
                    </div>
                    <strong>{tlBicimle(islem.tutarKurus)}</strong>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}
    </div>
  );
}
