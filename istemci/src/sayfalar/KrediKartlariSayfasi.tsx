import { useCallback, useEffect, useMemo, useState } from 'react';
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
  IslemTuru,
  KrediEkstre,
  KrediEkstreDetay,
  OdemeTipi,
} from '../tipler.ts';
import { bpYuzdeBicimle, tlBicimle } from '../yardimcilar/paraFormat.ts';

function islemTuruEtiketi(tur: IslemTuru): string {
  switch (tur) {
    case 'gelir':
      return 'Gelir';
    case 'gider':
      return 'Gider';
    case 'kredi_odemesi':
      return 'Kredi Ödemesi';
    case 'kredi_faizi':
      return 'Kredi Faizi';
  }
}

function islemRozetSinifi(tur: IslemTuru): string {
  switch (tur) {
    case 'gelir':
      return 'rozet rozet-basari';
    case 'gider':
      return 'rozet rozet-tehlike';
    case 'kredi_odemesi':
      return 'rozet rozet-bilgi';
    case 'kredi_faizi':
      return 'rozet rozet-uyari';
  }
}

function sonrakiDonemIlkGunu(donem: string): string {
  const yil = Number(donem.slice(0, 4));
  const ay = Number(donem.slice(5, 7));
  if (ay === 12) return `${String(yil + 1).padStart(4, '0')}-01-01`;
  return `${String(yil).padStart(4, '0')}-${String(ay + 1).padStart(2, '0')}-01`;
}

function tahminiDevirFaiziHesapla(kalanKurus: number, oranBp: number): number {
  if (kalanKurus <= 0 || oranBp <= 0) return 0;
  return Math.floor((kalanKurus * oranBp + 5000) / 10000);
}

export function KrediKartlariSayfasi() {
  const { token } = useOturum();
  const [aramaParametreleri, setAramaParametreleri] = useSearchParams();

  const [hesaplar, setHesaplar] = useState<Hesap[]>([]);
  const [ekstreler, setEkstreler] = useState<KrediEkstre[]>([]);
  const [kartHarcamalari, setKartHarcamalari] = useState<Islem[]>([]);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [gonderiliyor, setGonderiliyor] = useState(false);
  const [faizUygulaniyorId, setFaizUygulaniyorId] = useState<number | null>(
    null,
  );
  const [faizOnayEkstreId, setFaizOnayEkstreId] = useState<number | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [bilgiMesaji, setBilgiMesaji] = useState<string | null>(null);
  const [uyariMesaji, setUyariMesaji] = useState<string | null>(null);

  const [ekstreFormAcik, setEkstreFormAcik] = useState(false);
  const [duzenlenenEkstre, setDuzenlenenEkstre] = useState<KrediEkstre | null>(
    null,
  );
  const [odemeEkstresi, setOdemeEkstresi] = useState<KrediEkstre | null>(null);
  const [detay, setDetay] = useState<KrediEkstreDetay | null>(null);

  const krediKartlari = useMemo(
    () => hesaplar.filter((h) => h.tur === 'kredi'),
    [hesaplar],
  );
  const odemeHesaplari = useMemo(
    () => hesaplar.filter((h) => h.tur === 'nakit' || h.tur === 'banka'),
    [hesaplar],
  );

  const urlHesapId = aramaParametreleri.get('hesapId');
  const seciliKart =
    krediKartlari.find((k) => String(k.id) === urlHesapId) ??
    krediKartlari[0] ??
    null;

  // Birden fazla ödenmemiş ekstre varsa en yakın son ödeme tarihli olan öne çıkarılır.
  const siraliAcikEkstreler = useMemo(
    () =>
      ekstreler
        .filter((e) => !e.faizUygulandiMi && !e.tamamenOdendiMi)
        .sort(
          (a, b) =>
            a.sonOdemeTarihi.localeCompare(b.sonOdemeTarihi) ||
            a.donem.localeCompare(b.donem),
        ),
    [ekstreler],
  );

  const gecmisEkstreler = useMemo(
    () => ekstreler.filter((e) => e.faizUygulandiMi || e.tamamenOdendiMi),
    [ekstreler],
  );

  const oncelikliAcikEkstre = siraliAcikEkstreler[0] ?? null;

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

  function yeniEkstreAc() {
    setHata(null);
    setDuzenlenenEkstre(null);
    setOdemeEkstresi(null);
    setFaizOnayEkstreId(null);
    setEkstreFormAcik(true);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  function ekstreDuzenleAc(ekstre: KrediEkstre) {
    setHata(null);
    setOdemeEkstresi(null);
    setFaizOnayEkstreId(null);
    setDuzenlenenEkstre(ekstre);
    setEkstreFormAcik(true);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  function odemePaneliAc(ekstre: KrediEkstre) {
    setHata(null);
    setUyariMesaji(null);
    setEkstreFormAcik(false);
    setDuzenlenenEkstre(null);
    setFaizOnayEkstreId(null);
    setOdemeEkstresi(ekstre);
  }

  async function ekstreKaydetIslem(veri: {
    krediHesapId: number;
    donem: string;
    ekstreBorcuKurus: number;
    asgariOdemeKurus: number;
    sonOdemeTarihi: string;
    aylikFaizOraniBp: number;
  }): Promise<boolean> {
    if (!token) return false;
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
      } else {
        await krediEkstresiOlustur(veri, token);
        setBilgiMesaji(
          'Yeni kredi kartı ekstresi kaydedildi (varsa önceki açık dönem kendi oranıyla devredildi).',
        );
      }
      setDuzenlenenEkstre(null);
      setEkstreFormAcik(false);
      await verileriYukle();
      return true;
    } catch (err: unknown) {
      setHata(err instanceof ApiHatasi ? err.message : 'Ekstre kaydedilemedi.');
      return false;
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
  }): Promise<boolean> {
    if (!token || !odemeEkstresi) return false;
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
      // Güncel kart borcu, kalan ekstre borcu ve ödeme kaynağının bakiyesi taze veriyle yenilenir.
      await verileriYukle();
      if (detay?.ekstre.id === yanit.ekstre.id) {
        const tazeDetay = await krediEkstresiDetayGetir(yanit.ekstre.id, token);
        setDetay(tazeDetay);
      }
      return true;
    } catch (err: unknown) {
      // Başarısız ödemede form açık kalır ve kullanıcının girdiği alanlar korunur.
      setHata(err instanceof ApiHatasi ? err.message : 'Ödeme yapılamadı.');
      return false;
    } finally {
      setGonderiliyor(false);
    }
  }

  async function faizDevirIslem(ekstreId: number) {
    if (!token || faizUygulaniyorId !== null) return;
    setHata(null);
    setBilgiMesaji(null);
    setUyariMesaji(null);
    setFaizUygulaniyorId(ekstreId);
    try {
      const yanit = await krediEkstresiFaizUygula(ekstreId, token);
      setFaizOnayEkstreId(null);
      if (odemeEkstresi?.id === ekstreId) {
        setOdemeEkstresi(null);
      }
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
    } finally {
      setFaizUygulaniyorId(null);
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

  function ekstreKartiRender(ekstre: KrediEkstre, enYakinVadeMi: boolean) {
    const acikMi = !ekstre.faizUygulandiMi && !ekstre.tamamenOdendiMi;
    const odemeSecili = odemeEkstresi?.id === ekstre.id;
    const faizOnayAcik = faizOnayEkstreId === ekstre.id;
    const devirMatrahi = Math.min(
      ekstre.kalanEkstreBorcuKurus,
      ekstre.guncelKartBorcuKurus,
    );
    const tahminiFaiz = tahminiDevirFaiziHesapla(
      devirMatrahi,
      ekstre.aylikFaizOraniBp,
    );
    const faizTarihi = sonrakiDonemIlkGunu(ekstre.donem);

    return (
      <li
        key={ekstre.id}
        className={`kredi-ekstre-karti ${odemeSecili ? 'hesap-secili' : ''}`}
      >
        <div className="tekrarlayan-oge-ust">
          <div className="tekrarlayan-oge-baslik-grubu">
            <strong>{ekstre.donem} Dönemi</strong>
            {enYakinVadeMi && (
              <span className="rozet rozet-bilgi">En Yakın Vade</span>
            )}
            {ekstre.tamamenOdendiMi && (
              <span className="rozet rozet-basari">Tamamen Ödendi</span>
            )}
            {ekstre.asgariAltiUyari && (
              <span className="rozet rozet-uyari">Asgari Ödeme Altında</span>
            )}
            {ekstre.faizUygulandiMi && (
              <span className="rozet rozet-tehlike">Dönem Devretti</span>
            )}
          </div>
          <span className="bilgi islem-tarih-hucresi">
            Son Ödeme: <strong>{ekstre.sonOdemeTarihi}</strong> · Oran:{' '}
            <strong>{bpYuzdeBicimle(ekstre.aylikFaizOraniBp)}</strong>
          </span>
        </div>

        <dl className="kredi-ekstre-metrikler">
          <div>
            <dt>Ekstre Borcu</dt>
            <dd>{tlBicimle(ekstre.ekstreBorcuKurus)}</dd>
          </div>
          <div>
            <dt>Asgari Ödeme</dt>
            <dd>{tlBicimle(ekstre.asgariOdemeKurus)}</dd>
          </div>
          <div>
            <dt>Ödenen</dt>
            <dd className="metin-basari">{tlBicimle(ekstre.odenenKurus)}</dd>
          </div>
          <div>
            <dt>Kalan Ekstre</dt>
            <dd
              className={
                ekstre.kalanEkstreBorcuKurus > 0 ? 'metin-tehlike' : ''
              }
            >
              {tlBicimle(ekstre.kalanEkstreBorcuKurus)}
            </dd>
          </div>
        </dl>

        {ekstre.faizUygulandiMi && (
          <p className="bilgi hesap-arsiv-notu">
            Uygulanan Faiz:{' '}
            <strong className="metin-tehlike">
              {tlBicimle(ekstre.uygulananFaizKurus)}
            </strong>{' '}
            · Devreden Borç:{' '}
            <strong>{tlBicimle(ekstre.devredenBorcKurus)}</strong>
          </p>
        )}

        {faizOnayAcik && (
          <div
            className="onay-kutusu"
            role="group"
            aria-label={`${ekstre.donem} dönemi faiz devri onayı`}
          >
            <p>
              <strong>{ekstre.donem} dönemi faiz devri özeti:</strong>
            </p>
            <ul className="kredi-faiz-ozet-listesi">
              <li>
                Devre konu kalan borç:{' '}
                <strong>{tlBicimle(devirMatrahi)}</strong>
              </li>
              <li>
                Uygulanacak aylık oran:{' '}
                <strong>{bpYuzdeBicimle(ekstre.aylikFaizOraniBp)}</strong>
              </li>
              <li>
                Tahmini devir faizi:{' '}
                <strong className="metin-tehlike">
                  {tlBicimle(tahminiFaiz)}
                </strong>{' '}
                (kesin tutar sunucuda hesaplanır)
              </li>
              <li>
                Devredecek toplam borç:{' '}
                <strong>{tlBicimle(devirMatrahi + tahminiFaiz)}</strong>
              </li>
            </ul>
            <p className="bilgi" style={{ marginBottom: '0.6rem' }}>
              Onayladığınızda faiz <strong>{faizTarihi}</strong> tarihli ayrı{' '}
              <strong>&quot;Kredi Faizi&quot;</strong> gider kalemi olarak
              kaydedilir; bu ekstrenin tutarı/oranı kilitlenir ve bu eski
              döneme yeni ödeme kapatılır.
            </p>
            <div className="eylem-grubu">
              <button
                type="button"
                className="dugme-tehlike dugme-kucuk"
                disabled={faizUygulaniyorId !== null}
                onClick={() => void faizDevirIslem(ekstre.id)}
              >
                {faizUygulaniyorId === ekstre.id
                  ? 'Uygulanıyor…'
                  : 'Faiz Devrini Onayla'}
              </button>
              <button
                type="button"
                className="dugme-ikincil dugme-kucuk"
                disabled={faizUygulaniyorId === ekstre.id}
                onClick={() => setFaizOnayEkstreId(null)}
              >
                Vazgeç
              </button>
            </div>
          </div>
        )}

        <div className="tekrarlayan-oge-alt">
          <div className="eylem-grubu">
            {acikMi && (
              <button
                type="button"
                className="dugme-ana dugme-kucuk"
                onClick={() => odemePaneliAc(ekstre)}
              >
                {odemeSecili ? 'Ödeme Açık' : 'Ödeme Yap'}
              </button>
            )}
            {!ekstre.faizUygulandiMi && (
              <button
                type="button"
                className="dugme-ikincil dugme-kucuk"
                disabled={faizUygulaniyorId !== null}
                onClick={() =>
                  setFaizOnayEkstreId(faizOnayAcik ? null : ekstre.id)
                }
              >
                Dönemi Devret (Faiz)
              </button>
            )}
            <button
              type="button"
              className="dugme-ikincil dugme-kucuk"
              onClick={() => ekstreDuzenleAc(ekstre)}
            >
              Düzenle
            </button>
            <button
              type="button"
              className="dugme-ikincil dugme-kucuk"
              onClick={() => void detayAcIslem(ekstre.id)}
            >
              Hareketler
            </button>
          </div>
        </div>
      </li>
    );
  }

  if (yukleniyor) {
    return (
      <section className="kart">
        <Yukleniyor mesaj="Kredi kartı ve ekstre bilgileri yükleniyor…" />
      </section>
    );
  }

  const krediKullanimGenislik =
    seciliKart?.krediKullanimYuzdesi !== null &&
    seciliKart?.krediKullanimYuzdesi !== undefined
      ? Math.min(100, Math.max(0, seciliKart.krediKullanimYuzdesi))
      : null;

  return (
    <div className="sayfa-izgarasi">
      <section className="kart">
        <div className="islem-sayfa-ust">
          <div>
            <div className="islem-baslik-satiri">
              <h1>Kredi Kartları ve Ekstre Ödeme</h1>
            </div>
            <p className="bilgi">
              Kartınızın güncel borcunu ve dönem ekstrelerini ayrı ayrı
              izleyebilir, nakit veya banka hesabınızdan ödeme kaydedebilirsiniz.
              Kart ödemeleri gider raporunda ikinci kez sayılmaz; devir faizleri{' '}
              <strong>&quot;Kredi Faizi&quot;</strong> olarak ayrı gösterilir.
            </p>
          </div>

          {krediKartlari.length > 0 && (
            <label className="islem-filtre-alan kredi-kart-secici">
              <span>Kredi Kartı Seçimi</span>
              <select
                aria-label="Kredi Kartı Seçimi"
                value={seciliKart ? String(seciliKart.id) : ''}
                onChange={(e) => {
                  setEkstreFormAcik(false);
                  setDuzenlenenEkstre(null);
                  setOdemeEkstresi(null);
                  setFaizOnayEkstreId(null);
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
          <div className="bos-durum-kutusu" style={{ marginTop: '1rem' }}>
            <p className="bilgi">
              Henüz aktif bir kredi kartı hesabınız yok. Önce Hesaplar
              sayfasından bir kredi kartı hesabı oluşturun.
            </p>
            <Link to="/hesaplar" className="baglanti-dugme">
              Hesaplar Sayfasına Git
            </Link>
          </div>
        ) : (
          seciliKart && (
            <>
              <dl className="hesap-ozet-izgara">
                <div className="hesap-ozet-kutu">
                  <dt>Güncel Kart Borcu</dt>
                  <dd
                    className={seciliKart.borcKurus > 0 ? 'metin-tehlike' : ''}
                  >
                    {tlBicimle(seciliKart.borcKurus)}
                  </dd>
                  <span className="kredi-ozet-alt">
                    Tüm harcama ve ödemeler dâhil
                  </span>
                </div>

                <div className="hesap-ozet-kutu">
                  <dt>Açık Dönem Ekstre Borcu</dt>
                  <dd
                    className={
                      oncelikliAcikEkstre &&
                      oncelikliAcikEkstre.kalanEkstreBorcuKurus > 0
                        ? 'metin-tehlike'
                        : ''
                    }
                  >
                    {oncelikliAcikEkstre
                      ? tlBicimle(oncelikliAcikEkstre.kalanEkstreBorcuKurus)
                      : 'Açık ekstre yok'}
                  </dd>
                  {oncelikliAcikEkstre && (
                    <span className="kredi-ozet-alt">
                      {oncelikliAcikEkstre.donem} · Son ödeme:{' '}
                      {oncelikliAcikEkstre.sonOdemeTarihi}
                      {siraliAcikEkstreler.length > 1 &&
                        ` (+${siraliAcikEkstreler.length - 1} açık ekstre)`}
                    </span>
                  )}
                </div>

                <div className="hesap-ozet-kutu">
                  <dt>Kredi Limiti</dt>
                  <dd>
                    {seciliKart.krediLimitiKurus !== null
                      ? tlBicimle(seciliKart.krediLimitiKurus)
                      : 'Tanımlanmadı'}
                  </dd>
                </div>

                <div className="hesap-ozet-kutu">
                  <dt>Limit Kullanımı</dt>
                  <dd>
                    {seciliKart.krediKullanimYuzdesi !== null
                      ? `%${seciliKart.krediKullanimYuzdesi}`
                      : '—'}
                  </dd>
                  {krediKullanimGenislik !== null && (
                    <div className="cubuk" style={{ marginTop: '0.4rem' }}>
                      <div
                        className={`cubuk-dolu ${
                          (seciliKart.krediKullanimYuzdesi ?? 0) >= 100
                            ? 'asildi'
                            : (seciliKart.krediKullanimYuzdesi ?? 0) >= 80
                              ? 'uyari'
                              : 'normal'
                        }`}
                        style={{ width: `${krediKullanimGenislik}%` }}
                      />
                    </div>
                  )}
                </div>
              </dl>

              <div className="genel-bakis-arac-cubugu">
                <div className="eylem-grubu">
                  {oncelikliAcikEkstre && (
                    <button
                      type="button"
                      className="dugme-ana"
                      onClick={() => odemePaneliAc(oncelikliAcikEkstre)}
                    >
                      Ödeme Yap ({oncelikliAcikEkstre.donem})
                    </button>
                  )}
                  <button
                    type="button"
                    className={
                      ekstreFormAcik && !duzenlenenEkstre
                        ? 'dugme-ikincil'
                        : oncelikliAcikEkstre
                          ? 'dugme-ikincil'
                          : 'dugme-ana'
                    }
                    onClick={() => {
                      if (ekstreFormAcik && !duzenlenenEkstre) {
                        setEkstreFormAcik(false);
                      } else {
                        yeniEkstreAc();
                      }
                    }}
                  >
                    {ekstreFormAcik && !duzenlenenEkstre
                      ? 'Formu Kapat'
                      : '+ Yeni Ekstre Gir'}
                  </button>
                </div>
                {oncelikliAcikEkstre && (
                  <span className="bilgi kredi-ozet-ipucu">
                    Öncelikli vade: <strong>{oncelikliAcikEkstre.donem}</strong>{' '}
                    ({oncelikliAcikEkstre.sonOdemeTarihi})
                  </span>
                )}
              </div>
            </>
          )
        )}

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
        {bilgiMesaji && (
          <p className="basari-kutusu islem-bildirim-bosluk" role="status">
            {bilgiMesaji}
          </p>
        )}
        {uyariMesaji && (
          <div className="onay-kutusu" role="status">
            {uyariMesaji}
          </div>
        )}
      </section>

      {seciliKart && (
        <>
          {(ekstreFormAcik || duzenlenenEkstre) && (
            <section className="kart">
              <div className="tekrarlayan-kart-ust">
                <div className="islem-baslik-satiri">
                  <h2 className="tekrarlayan-kart-baslik">
                    {duzenlenenEkstre
                      ? `Ekstre Düzenle (${duzenlenenEkstre.donem})`
                      : 'Yeni Kredi Kartı Ekstresi Gir'}
                  </h2>
                </div>
                <button
                  type="button"
                  className="dugme-ikincil dugme-kucuk"
                  disabled={gonderiliyor}
                  onClick={() => {
                    setDuzenlenenEkstre(null);
                    setEkstreFormAcik(false);
                  }}
                >
                  Kapat
                </button>
              </div>
              <KrediEkstreFormu
                krediKartlari={krediKartlari}
                seciliKartId={seciliKart.id}
                sonDevredenBorcKurus={
                  ekstreler.find(
                    (e) =>
                      !duzenlenenEkstre || e.donem < duzenlenenEkstre.donem,
                  )?.devredenBorcKurus ?? 0
                }
                duzenlenen={duzenlenenEkstre}
                gonderiliyor={gonderiliyor}
                onKaydet={ekstreKaydetIslem}
                onIptal={() => {
                  setDuzenlenenEkstre(null);
                  setEkstreFormAcik(false);
                }}
              />
            </section>
          )}

          <div
            className={`kredi-ekstre-izgara ${odemeEkstresi ? 'odeme-acik' : ''}`}
          >
            <section className="kart">
              <div className="tekrarlayan-kart-ust">
                <div className="islem-baslik-satiri">
                  <h2 className="tekrarlayan-kart-baslik">
                    Dönem Ekstreleri ({seciliKart.ad})
                  </h2>
                  <span className="rozet">{ekstreler.length}</span>
                </div>
              </div>

              {ekstreler.length === 0 ? (
                <div className="bos-durum-kutusu" role="status">
                  <p className="bilgi">
                    {seciliKart.borcKurus > 0
                      ? `Bu kartta ${tlBicimle(seciliKart.borcKurus)} güncel borç bulunuyor; ancak henüz dönem ekstresi oluşturulmamış.`
                      : 'Bu kart için henüz ekstre girilmemiş.'}
                  </p>
                  <ol className="kredi-rehber-adimlar">
                    <li>
                      Önce <strong>+ Yeni Ekstre Gir</strong> ile dönem borcu,
                      asgari ödeme ve son ödeme tarihini kaydedin.
                    </li>
                    <li>
                      Ardından oluşan ekstrenin yanındaki{' '}
                      <strong>Ödeme Yap</strong> düğmesiyle nakit veya banka
                      hesabınızdan ödeme yapın.
                    </li>
                  </ol>
                  <button
                    type="button"
                    className="dugme-ana"
                    onClick={yeniEkstreAc}
                  >
                    + Yeni Ekstre Gir
                  </button>
                </div>
              ) : (
                <div className="kredi-ekstre-gruplar">
                  <div>
                    <h3 className="kredi-bolum-baslik">
                      Ödenmemiş Ekstreler ({siraliAcikEkstreler.length})
                    </h3>
                    {siraliAcikEkstreler.length === 0 ? (
                      <p className="bilgi">
                        Ödenmemiş açık dönem ekstresi bulunmuyor.
                      </p>
                    ) : (
                      <ul className="tekrarlayan-kart-listesi">
                        {siraliAcikEkstreler.map((ekstre, indeks) =>
                          ekstreKartiRender(
                            ekstre,
                            siraliAcikEkstreler.length > 1 && indeks === 0,
                          ),
                        )}
                      </ul>
                    )}
                  </div>

                  {gecmisEkstreler.length > 0 && (
                    <div>
                      <h3 className="kredi-bolum-baslik">
                        Geçmiş Ekstreler ({gecmisEkstreler.length})
                      </h3>
                      <ul className="tekrarlayan-kart-listesi">
                        {gecmisEkstreler.map((ekstre) =>
                          ekstreKartiRender(ekstre, false),
                        )}
                      </ul>
                    </div>
                  )}
                </div>
              )}
            </section>

            {odemeEkstresi && (
              <section className="kart kredi-odeme-panel">
                <div className="tekrarlayan-kart-ust">
                  <div className="islem-baslik-satiri">
                    <h2 className="tekrarlayan-kart-baslik">
                      Ödeme Yap — {odemeEkstresi.donem}
                    </h2>
                  </div>
                  <button
                    type="button"
                    className="dugme-ikincil dugme-kucuk"
                    disabled={gonderiliyor}
                    onClick={() => setOdemeEkstresi(null)}
                  >
                    Kapat
                  </button>
                </div>
                <KrediOdemeFormu
                  ekstre={odemeEkstresi}
                  odemeHesaplari={odemeHesaplari}
                  gonderiliyor={gonderiliyor}
                  onOde={odemeIslem}
                  onKapat={() => setOdemeEkstresi(null)}
                />
              </section>
            )}
          </div>

          {detay && (
            <section className="kart">
              <div className="tekrarlayan-kart-ust">
                <h2 className="tekrarlayan-kart-baslik">
                  {detay.ekstre.donem} Dönemi Ödeme & Faiz Hareketleri
                </h2>
                <button
                  type="button"
                  className="dugme-ikincil dugme-kucuk"
                  onClick={() => setDetay(null)}
                >
                  Kapat
                </button>
              </div>
              {detay.hareketler.length === 0 ? (
                <div className="bos-durum-kutusu" role="status">
                  <p className="bilgi">
                    Bu ekstre dönemine bağlı henüz ödeme veya faiz kaydı yok.
                  </p>
                </div>
              ) : (
                <ul className="liste-kutusu">
                  {detay.hareketler.map((h) => (
                    <li key={h.id} className="liste-ogesi">
                      <div className="tekrarlayan-oge-meta">
                        <strong className="islem-tarih-hucresi">
                          {h.tarih}
                        </strong>
                        <span className={islemRozetSinifi(h.tur)}>
                          {islemTuruEtiketi(h.tur)}
                        </span>
                        <span className="rozet">{h.kategoriAdi}</span>
                        {h.asgariAltiUyari && (
                          <span className="rozet rozet-uyari">Asgari Altı</span>
                        )}
                        <span className="bilgi">
                          {h.hesapAdi} — {h.aciklama || 'Açıklama yok'}
                        </span>
                      </div>
                      <strong
                        className={`tutar-hucresi ${
                          h.tur === 'kredi_faizi'
                            ? 'metin-tehlike'
                            : 'metin-basari'
                        }`}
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
            <div className="tekrarlayan-kart-ust">
              <h2 className="tekrarlayan-kart-baslik">
                Son Kart Hareketleri ({seciliKart.ad})
              </h2>
              <Link
                to={`/islemler?hesapId=${seciliKart.id}`}
                className="dugme-ikincil dugme-kucuk baglanti-ikincil"
              >
                Tüm İşlemlerde Aç
              </Link>
            </div>
            {kartHarcamalari.length === 0 ? (
              <div className="bos-durum-kutusu" role="status">
                <p className="bilgi">
                  Bu karta ait henüz harcama, ödeme veya faiz kaydı yok.
                </p>
              </div>
            ) : (
              <ul className="liste-kutusu">
                {kartHarcamalari.map((islem) => (
                  <li key={islem.id} className="liste-ogesi">
                    <div className="tekrarlayan-oge-meta">
                      <strong className="islem-tarih-hucresi">
                        {islem.tarih}
                      </strong>
                      <span className={islemRozetSinifi(islem.tur)}>
                        {islemTuruEtiketi(islem.tur)}
                      </span>
                      <span className="rozet">{islem.kategoriAdi}</span>
                      {islem.asgariAltiUyari && (
                        <span className="rozet rozet-uyari">Asgari Altı</span>
                      )}
                      <span className="bilgi">
                        {islem.aciklama || 'Açıklama yok'}
                      </span>
                    </div>
                    <strong
                      className={`tutar-hucresi ${
                        islem.tur === 'kredi_odemesi'
                          ? 'metin-basari'
                          : 'metin-tehlike'
                      }`}
                    >
                      {islem.tur === 'kredi_odemesi' ? '+' : '-'}
                      {tlBicimle(islem.tutarKurus)}
                    </strong>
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
