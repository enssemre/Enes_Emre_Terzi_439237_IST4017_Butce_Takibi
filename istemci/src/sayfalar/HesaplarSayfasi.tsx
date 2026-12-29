import { useCallback, useEffect, useState } from 'react';
import {
  hesapGecmisIslemleriGetir,
  hesapGuncelle,
  hesapOlustur,
  hesapOzetiniGetir,
  hesapSil,
  hesaplariGetir,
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
  IslemCiktiTuru,
} from '../tipler.ts';
import { tlBicimle } from '../yardimcilar/paraFormat.ts';

function islemTuruEtiketi(tur: IslemCiktiTuru): string {
  switch (tur) {
    case 'gelir':
      return 'Gelir';
    case 'gider':
      return 'Gider';
    case 'kredi_odemesi':
      return 'Kredi Ödemesi';
  }
}

export function HesaplarSayfasi() {
  const { token, profiliYenile } = useOturum();

  const [ozet, setOzet] = useState<HesapOzeti | null>(null);
  const [hesaplar, setHesaplar] = useState<Hesap[]>([]);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [gonderiliyor, setGonderiliyor] = useState(false);
  const [islemSuruyorHesapId, setIslemSuruyorHesapId] = useState<number | null>(
    null,
  );
  const [hata, setHata] = useState<string | null>(null);
  const [bilgiMesaji, setBilgiMesaji] = useState<string | null>(null);

  const [duzenlenen, setDuzenlenen] = useState<Hesap | null>(null);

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
          hesaplariGetir(token, signal),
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
    [token],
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

  async function silIslem(hesapId: number) {
    if (!token || islemSuruyorHesapId !== null) return;
    setHata(null);
    setBilgiMesaji(null);
    setIslemSuruyorHesapId(hesapId);
    try {
      await hesapSil(hesapId, token);
      if (duzenlenen?.id === hesapId) setDuzenlenen(null);
      if (gecmisHesap?.id === hesapId) setGecmisHesap(null);
      setBilgiMesaji('Hesap silindi.');
      await Promise.all([verileriYukle(), profiliYenile()]);
    } catch (err: unknown) {
      setHata(err instanceof ApiHatasi ? err.message : 'Hesap silinemedi.');
    } finally {
      setIslemSuruyorHesapId(null);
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
              <h1>Hesaplar</h1>
            </div>
            <p className="bilgi">
              Nakit, banka ve kredi hesaplarınızın güncel bakiyelerini buradan
              yönetebilirsiniz. Kredi hesabında giderler bakiyeyi düşürür
              (borcu artırır), gelirler bakiyeyi artırarak borcu azaltır.
            </p>
          </div>
        </div>

        {ozet && (
          <dl className="hesap-ozet-izgara uc-kutu">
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
              <dt>Kredi Hesapları Toplamı</dt>
              <dd className={ozet.krediToplamKurus < 0 ? 'metin-tehlike' : ''}>
                {tlBicimle(ozet.krediToplamKurus)}
              </dd>
            </div>
            <div className="hesap-ozet-kutu">
              <dt>Net Bakiye</dt>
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
            <div className="islem-baslik-satiri">
              <h2 className="tekrarlayan-kart-baslik">Finans Hesaplarım</h2>
              <span className="rozet">{ozet?.hesapSayisi ?? hesaplar.length}</span>
            </div>
            <p className="bilgi">
              İşlem geçmişi bulunan hesaplar geçmiş raporları korumak için
              silinemez.
            </p>
          </div>

          {yukleniyor ? (
            <Yukleniyor mesaj="Hesaplar yükleniyor…" />
          ) : hesaplar.length === 0 ? (
            <div className="bos-durum-kutusu" role="status">
              <p className="bilgi">
                Henüz finans hesabınız bulunmuyor. Soldaki formdan yeni hesap
                ekleyebilirsiniz.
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
                  onSil={silIslem}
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
