import { useCallback, useEffect, useState } from 'react';
import {
  hesapArsivle,
  hesapGecmisIslemleriGetir,
  hesapGeriYukle,
  hesapGuncelle,
  hesapOlustur,
  hesapOzetiniGetir,
  hesaplariGetir,
  hesaplariTopluArsivle,
} from '../api/hesaplar.ts';
import { ApiHatasi } from '../api/istemci.ts';
import { HataMesaji } from '../bilesenler/HataMesaji.tsx';
import { HesapFormu } from '../bilesenler/HesapFormu.tsx';
import { HesapKarti } from '../bilesenler/HesapKarti.tsx';
import { Yukleniyor } from '../bilesenler/Yukleniyor.tsx';
import { useOturum } from '../hooks/useOturum.ts';
import type {
  Hesap,
  HesapIslemGecmisi,
  HesapOzeti,
  HesapTuru,
} from '../tipler.ts';
import { tlBicimle } from '../yardimcilar/paraFormat.ts';

type SekmeTuru = 'aktif' | 'arsiv';

export function HesaplarSayfasi() {
  const { token, profiliYenile } = useOturum();

  const [ozet, setOzet] = useState<HesapOzeti | null>(null);
  const [hesaplar, setHesaplar] = useState<Hesap[]>([]);
  const [sekme, setSekme] = useState<SekmeTuru>('aktif');
  const [yukleniyor, setYukleniyor] = useState(true);
  const [gonderiliyor, setGonderiliyor] = useState(false);
  const [hata, setHata] = useState<string | null>(null);
  const [bilgiMesaji, setBilgiMesaji] = useState<string | null>(null);

  const [duzenlenen, setDuzenlenen] = useState<Hesap | null>(null);
  const [topluArsivTuru, setTopluArsivTuru] = useState<'tumu' | HesapTuru>('tumu');
  const [topluOnayAcik, setTopluOnayAcik] = useState(false);

  const [gecmisHesap, setGecmisHesap] = useState<Hesap | null>(null);
  const [gecmisIslemler, setGecmisIslemler] = useState<HesapIslemGecmisi[]>([]);
  const [gecmisYukleniyor, setGecmisYukleniyor] = useState(false);

  const verileriYukle = useCallback(
    async (signal?: AbortSignal) => {
      if (!token) return;
      setYukleniyor(true);
      try {
        const [ozetVeri, listeVeri] = await Promise.all([
          hesapOzetiniGetir(token, signal),
          hesaplariGetir(token, sekme, signal),
        ]);
        setOzet(ozetVeri);
        setHesaplar(listeVeri);
        setHata(null);
      } catch (err: unknown) {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setHata(err instanceof ApiHatasi ? err.message : 'Hesaplar yüklenemedi.');
      } finally {
        setYukleniyor(false);
      }
    },
    [sekme, token],
  );

  useEffect(() => {
    const denetleyici = new AbortController();
    void verileriYukle(denetleyici.signal);
    return () => denetleyici.abort();
  }, [verileriYukle]);

  async function kaydetIslem(veri: {
    ad: string;
    tur: HesapTuru;
    acilisKurus: number;
    krediLimitiKurus: number | null;
  }) {
    if (!token) return;
    setHata(null);
    setBilgiMesaji(null);
    setGonderiliyor(true);
    try {
      if (duzenlenen) {
        await hesapGuncelle(
          duzenlenen.id,
          {
            ad: veri.ad,
            acilisKurus: veri.acilisKurus,
            krediLimitiKurus: veri.krediLimitiKurus,
          },
          token,
        );
        setBilgiMesaji('Hesap güncellendi.');
        setDuzenlenen(null);
      } else {
        await hesapOlustur(veri, token);
        setBilgiMesaji('Yeni finans hesabı eklendi.');
      }
      await Promise.all([verileriYukle(), profiliYenile()]);
    } catch (err: unknown) {
      setHata(err instanceof ApiHatasi ? err.message : 'Hesap kaydedilemedi.');
    } finally {
      setGonderiliyor(false);
    }
  }

  async function arsivleIslem(hesapId: number) {
    if (!token) return;
    setHata(null);
    setBilgiMesaji(null);
    try {
      await hesapArsivle(hesapId, token);
      if (duzenlenen?.id === hesapId) setDuzenlenen(null);
      setBilgiMesaji('Hesap 30 günlük arşive alındı.');
      await Promise.all([verileriYukle(), profiliYenile()]);
    } catch (err: unknown) {
      setHata(err instanceof ApiHatasi ? err.message : 'Hesap arşivlenemedi.');
    }
  }

  async function geriYukleIslem(hesapId: number) {
    if (!token) return;
    setHata(null);
    setBilgiMesaji(null);
    try {
      await hesapGeriYukle(hesapId, token);
      setBilgiMesaji('Hesap arşivden geri yüklendi.');
      await Promise.all([verileriYukle(), profiliYenile()]);
    } catch (err: unknown) {
      setHata(err instanceof ApiHatasi ? err.message : 'Hesap geri yüklenemedi.');
    }
  }

  async function topluArsivleIslem() {
    if (!token) return;
    setHata(null);
    setBilgiMesaji(null);
    try {
      const yanit = await hesaplariTopluArsivle(
        { tur: topluArsivTuru === 'tumu' ? null : topluArsivTuru },
        token,
      );
      setTopluOnayAcik(false);
      setDuzenlenen(null);
      setBilgiMesaji(yanit.mesaj);
      await Promise.all([verileriYukle(), profiliYenile()]);
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi ? err.message : 'Toplu arşivleme başarısız.',
      );
    }
  }

  async function gecmisGosterIslem(hesap: Hesap) {
    if (!token) return;
    setGecmisHesap(hesap);
    setGecmisYukleniyor(true);
    try {
      const kayitlar = await hesapGecmisIslemleriGetir(hesap.id, token);
      setGecmisIslemler(kayitlar);
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi ? err.message : 'Geçmiş işlemler alınamadı.',
      );
      setGecmisIslemler([]);
    } finally {
      setGecmisYukleniyor(false);
    }
  }

  return (
    <div className="sayfa-izgarasi">
      <section className="kart">
        <h1>Finans Hesapları Özeti</h1>
        {ozet && (
          <dl className="durum-listesi">
            <div>
              <dt>Nakit / Banka Toplamı</dt>
              <dd>{tlBicimle(ozet.nakitBankaToplamKurus)}</dd>
            </div>
            <div>
              <dt>Eksi Bakiye Borcu</dt>
              <dd className={ozet.eksiBakiyeBorcKurus > 0 ? 'metin-tehlike' : ''}>
                {tlBicimle(ozet.eksiBakiyeBorcKurus)}
              </dd>
            </div>
            <div>
              <dt>Kredi Kartı Borcu</dt>
              <dd className={ozet.krediBorcuKurus > 0 ? 'metin-tehlike' : ''}>
                {tlBicimle(ozet.krediBorcuKurus)}
              </dd>
            </div>
            <div>
              <dt>Borç Düşülmüş Net Bakiye</dt>
              <dd className={ozet.netBakiyeKurus < 0 ? 'metin-tehlike' : ''}>
                {tlBicimle(ozet.netBakiyeKurus)}
              </dd>
            </div>
          </dl>
        )}
      </section>

      <section className="kart">
        <h2>{duzenlenen ? `Düzenle: ${duzenlenen.ad}` : 'Yeni Finans Hesabı Ekle'}</h2>
        <HataMesaji mesaj={hata} />
        {bilgiMesaji && <p className="basari-kutusu">{bilgiMesaji}</p>}
        <HesapFormu
          duzenlenen={duzenlenen}
          gonderiliyor={gonderiliyor}
          onKaydet={kaydetIslem}
          onIptal={() => setDuzenlenen(null)}
        />
      </section>

      <section className="kart">
        <div className="sekme-satiri">
          <div className="eylem-grubu">
            <button
              type="button"
              className={sekme === 'aktif' ? 'dugme-ana' : 'dugme-ikincil'}
              onClick={() => setSekme('aktif')}
            >
              Aktif Hesaplar ({ozet?.aktifHesapSayisi ?? 0})
            </button>
            <button
              type="button"
              className={sekme === 'arsiv' ? 'dugme-ana' : 'dugme-ikincil'}
              onClick={() => setSekme('arsiv')}
            >
              30 Günlük Arşiv ({ozet?.arsivliHesapSayisi ?? 0})
            </button>
          </div>

          {sekme === 'aktif' && hesaplar.length > 0 && (
            <div className="eylem-grubu">
              <select
                aria-label="Toplu arşivlenecek hesap türü"
                value={topluArsivTuru}
                onChange={(e) =>
                  setTopluArsivTuru(e.target.value as 'tumu' | HesapTuru)
                }
              >
                <option value="tumu">Tüm Aktif Hesaplar</option>
                <option value="nakit">Yalnız Nakit</option>
                <option value="banka">Yalnız Banka</option>
                <option value="kredi">Yalnız Kredi Kartı</option>
              </select>
              <button
                type="button"
                className="dugme-tehlike"
                onClick={() => setTopluOnayAcik(true)}
              >
                Seçili Grubu Arşive Al
              </button>
            </div>
          )}
        </div>

        {topluOnayAcik && (
          <div className="onay-kutusu">
            <p>
              Seçili gruptaki aktif hesaplar 30 gün boyunca arşive taşınacak;
              bu sürede geri yüklenebilir ancak yeni işlem yapılamaz. 30 gün
              dolduğunda hesaplar ve işlem geçmişleri kalıcı olarak silinir.
            </p>
            <div className="eylem-grubu">
              <button
                type="button"
                className="dugme-tehlike"
                onClick={() => void topluArsivleIslem()}
              >
                Toplu Arşivlemeyi Onayla
              </button>
              <button
                type="button"
                className="dugme-ikincil"
                onClick={() => setTopluOnayAcik(false)}
              >
                Vazgeç
              </button>
            </div>
          </div>
        )}

        {yukleniyor ? (
          <Yukleniyor mesaj="Hesaplar yükleniyor…" />
        ) : hesaplar.length === 0 ? (
          <p className="bilgi">
            {sekme === 'aktif'
              ? 'Aktif finans hesabınız bulunmuyor. Yukarıdan yeni hesap ekleyebilir veya arşivden geri yükleyebilirsiniz.'
              : 'Arşivde bekleyen hesabınız bulunmuyor.'}
          </p>
        ) : (
          <div className="hesap-listesi">
            {hesaplar.map((hesap) => (
              <HesapKarti
                key={hesap.id}
                hesap={hesap}
                seciliMi={gecmisHesap?.id === hesap.id}
                onDuzenle={setDuzenlenen}
                onArsivle={arsivleIslem}
                onGeriYukle={geriYukleIslem}
                onGecmisGoster={gecmisGosterIslem}
              />
            ))}
          </div>
        )}
      </section>

      {gecmisHesap && (
        <section className="kart">
          <div className="sekme-satiri">
            <h2>Geçmiş İşlemler: {gecmisHesap.ad}</h2>
            <button
              type="button"
              className="dugme-ikincil"
              onClick={() => setGecmisHesap(null)}
            >
              Kapat
            </button>
          </div>
          {gecmisYukleniyor ? (
            <Yukleniyor mesaj="Geçmiş işlemler yükleniyor…" />
          ) : gecmisIslemler.length === 0 ? (
            <p className="bilgi">Bu hesaba ait henüz işlem kaydı bulunmuyor.</p>
          ) : (
            <ul className="liste-kutusu">
              {gecmisIslemler.map((islem) => (
                <li key={islem.id} className="liste-ogesi">
                  <span>
                    <strong>{islem.tarih}</strong> · {islem.tur} —{' '}
                    {islem.aciklama || 'Açıklama yok'}
                  </span>
                  <strong>{tlBicimle(islem.tutarKurus)}</strong>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  );
}
