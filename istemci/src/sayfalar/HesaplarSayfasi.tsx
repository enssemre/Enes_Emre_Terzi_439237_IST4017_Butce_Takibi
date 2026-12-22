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
  IslemTuru,
} from '../tipler.ts';
import { tlBicimle } from '../yardimcilar/paraFormat.ts';

type SekmeTuru = 'aktif' | 'arsiv';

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

export function HesaplarSayfasi() {
  const { token, profiliYenile } = useOturum();

  const [ozet, setOzet] = useState<HesapOzeti | null>(null);
  const [hesaplar, setHesaplar] = useState<Hesap[]>([]);
  const [sekme, setSekme] = useState<SekmeTuru>('aktif');
  const [yukleniyor, setYukleniyor] = useState(true);
  const [gonderiliyor, setGonderiliyor] = useState(false);
  const [islemSuruyorHesapId, setIslemSuruyorHesapId] = useState<number | null>(
    null,
  );
  const [topluArsivleniyor, setTopluArsivleniyor] = useState(false);
  const [hata, setHata] = useState<string | null>(null);
  const [bilgiMesaji, setBilgiMesaji] = useState<string | null>(null);

  const [duzenlenen, setDuzenlenen] = useState<Hesap | null>(null);
  const [topluArsivTuru, setTopluArsivTuru] = useState<'tumu' | HesapTuru>(
    'tumu',
  );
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
        setHata(
          err instanceof ApiHatasi ? err.message : 'Hesaplar yüklenemedi.',
        );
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
    if (!token || gonderiliyor) return;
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
    if (!token || islemSuruyorHesapId !== null || topluArsivleniyor) return;
    setHata(null);
    setBilgiMesaji(null);
    setIslemSuruyorHesapId(hesapId);
    try {
      await hesapArsivle(hesapId, token);
      if (duzenlenen?.id === hesapId) setDuzenlenen(null);
      setBilgiMesaji('Hesap 30 günlük arşive alındı.');
      await Promise.all([verileriYukle(), profiliYenile()]);
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi ? err.message : 'Hesap arşivlenemedi.',
      );
    } finally {
      setIslemSuruyorHesapId(null);
    }
  }

  async function geriYukleIslem(hesapId: number) {
    if (!token || islemSuruyorHesapId !== null || topluArsivleniyor) return;
    setHata(null);
    setBilgiMesaji(null);
    setIslemSuruyorHesapId(hesapId);
    try {
      await hesapGeriYukle(hesapId, token);
      setBilgiMesaji('Hesap arşivden geri yüklendi.');
      await Promise.all([verileriYukle(), profiliYenile()]);
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi ? err.message : 'Hesap geri yüklenemedi.',
      );
    } finally {
      setIslemSuruyorHesapId(null);
    }
  }

  async function topluArsivleIslem() {
    if (!token || topluArsivleniyor || islemSuruyorHesapId !== null) return;
    setHata(null);
    setBilgiMesaji(null);
    setTopluArsivleniyor(true);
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
    } finally {
      setTopluArsivleniyor(false);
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

  function duzenleSec(hesap: Hesap) {
    setDuzenlenen(hesap);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  return (
    <div className="sayfa-izgarasi">
      <section className="kart">
        <div className="islem-sayfa-ust">
          <div>
            <div className="islem-baslik-satiri">
              <h1>Finans Hesapları Özeti</h1>
            </div>
            <p className="bilgi">
              Nakit, banka ve kredi kartı hesaplarınızın güncel bakiye, borç ve
              30 günlük arşiv durumunu tek ekrandan yönetebilirsiniz.
            </p>
          </div>
        </div>

        {ozet && (
          <dl className="hesap-ozet-izgara">
            <div className="hesap-ozet-kutu">
              <dt>Nakit / Banka Toplamı</dt>
              <dd
                className={
                  ozet.nakitBankaToplamKurus < 0 ? 'metin-tehlike' : ''
                }
              >
                {tlBicimle(ozet.nakitBankaToplamKurus)}
              </dd>
            </div>
            <div className="hesap-ozet-kutu">
              <dt>Eksi Bakiye Borcu</dt>
              <dd
                className={ozet.eksiBakiyeBorcKurus > 0 ? 'metin-tehlike' : ''}
              >
                {tlBicimle(ozet.eksiBakiyeBorcKurus)}
              </dd>
            </div>
            <div className="hesap-ozet-kutu">
              <dt>Kredi Kartı Borcu</dt>
              <dd className={ozet.krediBorcuKurus > 0 ? 'metin-tehlike' : ''}>
                {tlBicimle(ozet.krediBorcuKurus)}
              </dd>
            </div>
            <div className="hesap-ozet-kutu">
              <dt>Borç Düşülmüş Net Bakiye</dt>
              <dd
                className={
                  ozet.netBakiyeKurus < 0 ? 'metin-tehlike' : 'metin-basari'
                }
              >
                {tlBicimle(ozet.netBakiyeKurus)}
              </dd>
            </div>
          </dl>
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
      </section>

      <div className="hesaplar-ana-izgara">
        <section className="kart hesap-form-karti">
          <div className="tekrarlayan-kart-ust">
            <div className="islem-baslik-satiri">
              <h2 className="tekrarlayan-kart-baslik">
                {duzenlenen ? 'Hesabı Düzenle' : 'Yeni Finans Hesabı Ekle'}
              </h2>
              {duzenlenen && (
                <span className="rozet rozet-uyari">{duzenlenen.ad}</span>
              )}
            </div>
          </div>
          <HesapFormu
            duzenlenen={duzenlenen}
            gonderiliyor={gonderiliyor}
            onKaydet={kaydetIslem}
            onIptal={() => setDuzenlenen(null)}
          />
        </section>

        <section className="kart">
          <div className="hesaplar-liste-ust">
            <div
              className="eylem-grubu"
              role="group"
              aria-label="Hesap görünümü"
            >
              <button
                type="button"
                className={
                  sekme === 'aktif'
                    ? 'dugme-ana dugme-kucuk'
                    : 'dugme-ikincil dugme-kucuk'
                }
                onClick={() => {
                  setTopluOnayAcik(false);
                  setSekme('aktif');
                }}
              >
                Aktif Hesaplar ({ozet?.aktifHesapSayisi ?? 0})
              </button>
              <button
                type="button"
                className={
                  sekme === 'arsiv'
                    ? 'dugme-ana dugme-kucuk'
                    : 'dugme-ikincil dugme-kucuk'
                }
                onClick={() => {
                  setTopluOnayAcik(false);
                  setSekme('arsiv');
                }}
              >
                30 Günlük Arşiv ({ozet?.arsivliHesapSayisi ?? 0})
              </button>
            </div>

            {sekme === 'aktif' && hesaplar.length > 0 && (
              <div className="hesap-toplu-arsiv">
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
                  className="dugme-tehlike dugme-kucuk"
                  disabled={topluArsivleniyor || islemSuruyorHesapId !== null}
                  onClick={() => setTopluOnayAcik(true)}
                >
                  Seçili Grubu Arşive Al
                </button>
              </div>
            )}
          </div>

          {topluOnayAcik && (
            <div
              className="onay-kutusu"
              role="group"
              aria-label="Toplu arşivleme onayı"
            >
              <p>
                Seçili gruptaki aktif hesaplar 30 gün boyunca arşive taşınacak;
                bu sürede geri yüklenebilir ancak yeni işlem yapılamaz. 30 gün
                dolduğunda hesaplar ve işlem geçmişleri kalıcı olarak silinir.
              </p>
              <div className="eylem-grubu">
                <button
                  type="button"
                  className="dugme-tehlike dugme-kucuk"
                  disabled={topluArsivleniyor}
                  onClick={() => void topluArsivleIslem()}
                >
                  {topluArsivleniyor
                    ? 'Arşivleniyor…'
                    : 'Toplu Arşivlemeyi Onayla'}
                </button>
                <button
                  type="button"
                  className="dugme-ikincil dugme-kucuk"
                  disabled={topluArsivleniyor}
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
            <div className="bos-durum-kutusu" role="status">
              <p className="bilgi">
                {sekme === 'aktif'
                  ? 'Aktif finans hesabınız bulunmuyor. Soldaki formdan yeni hesap ekleyebilir veya arşivden geri yükleyebilirsiniz.'
                  : 'Arşivde bekleyen hesabınız bulunmuyor.'}
              </p>
            </div>
          ) : (
            <div className="hesap-kart-listesi">
              {hesaplar.map((hesap) => (
                <HesapKarti
                  key={hesap.id}
                  hesap={hesap}
                  seciliMi={gecmisHesap?.id === hesap.id}
                  islemSuruyor={islemSuruyorHesapId === hesap.id}
                  onDuzenle={duzenleSec}
                  onArsivle={arsivleIslem}
                  onGeriYukle={geriYukleIslem}
                  onGecmisGoster={gecmisGosterIslem}
                />
              ))}
            </div>
          )}
        </section>
      </div>

      {gecmisHesap && (
        <section className="kart">
          <div className="tekrarlayan-kart-ust">
            <h2 className="tekrarlayan-kart-baslik">
              Geçmiş İşlemler: {gecmisHesap.ad}
            </h2>
            <button
              type="button"
              className="dugme-ikincil dugme-kucuk"
              onClick={() => setGecmisHesap(null)}
            >
              Kapat
            </button>
          </div>
          {gecmisYukleniyor ? (
            <Yukleniyor mesaj="Geçmiş işlemler yükleniyor…" />
          ) : gecmisIslemler.length === 0 ? (
            <div className="bos-durum-kutusu" role="status">
              <p className="bilgi">
                Bu hesaba ait henüz işlem kaydı bulunmuyor.
              </p>
            </div>
          ) : (
            <ul className="liste-kutusu">
              {gecmisIslemler.map((islem) => (
                <li key={islem.id} className="liste-ogesi">
                  <span>
                    <strong className="islem-tarih-hucresi">
                      {islem.tarih}
                    </strong>{' '}
                    · <span className="rozet">{islemTuruEtiketi(islem.tur)}</span>{' '}
                    — {islem.aciklama || 'Açıklama yok'}
                  </span>
                  <strong className="tutar-hucresi">
                    {tlBicimle(islem.tutarKurus)}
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
