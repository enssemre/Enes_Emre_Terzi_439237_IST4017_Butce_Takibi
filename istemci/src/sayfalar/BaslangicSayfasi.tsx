import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, Navigate, useSearchParams } from 'react-router';
import { genelBakisGetir } from '../api/butceler.ts';
import { ApiHatasi } from '../api/istemci.ts';
import {
  tekrarlayanAtla,
  tekrarlayanOnayla,
  vadesiGelenleriGetir,
} from '../api/tekrarlayanlar.ts';
import { ButceCubugu } from '../bilesenler/ButceCubugu.tsx';
import { HataMesaji } from '../bilesenler/HataMesaji.tsx';
import { KategoriDagilimGrafigi } from '../bilesenler/KategoriDagilimGrafigi.tsx';
import { Yukleniyor } from '../bilesenler/Yukleniyor.tsx';
import { useOturum } from '../hooks/useOturum.ts';
import type { VadesiGelenTekrarlayan } from '../tipler.ts';
import {
  genelBakisYukleyiciOlustur,
  type GenelBakisDurumu,
} from '../yardimcilar/genelBakisYukleyici.ts';
import { tlBicimle } from '../yardimcilar/paraFormat.ts';
import { ayDegistir } from '../yardimcilar/raporYardimcilari.ts';

function bugununAyi(): string {
  const simdi = new Date();
  const yil = simdi.getFullYear();
  const ay = String(simdi.getMonth() + 1).padStart(2, '0');
  return `${yil}-${ay}`;
}

function gecerliAyCoz(deger: string | null): string {
  if (deger && /^\d{4}-(0[1-9]|1[0-2])$/.test(deger)) {
    return deger;
  }
  return bugununAyi();
}

export function BaslangicSayfasi() {
  const { kullanici, token } = useOturum();
  const [aramaParametreleri, setAramaParametreleri] = useSearchParams();
  const seciliAy = gecerliAyCoz(aramaParametreleri.get('ay'));

  const ayGuncelle = useCallback(
    (yeniAy: string) => {
      if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(yeniAy)) return;
      setAramaParametreleri((onceki) => {
        const yeni = new URLSearchParams(onceki);
        yeni.set('ay', yeniAy);
        return yeni;
      });
    },
    [setAramaParametreleri],
  );

  const [durum, setDurum] = useState<GenelBakisDurumu>(() => ({
    ay: seciliAy,
    veri: null,
    yukleniyor: true,
    hata: null,
  }));
  const [vadesiGelenler, setVadesiGelenler] = useState<
    VadesiGelenTekrarlayan[]
  >([]);
  const [bildirimHata, setBildirimHata] = useState<string | null>(null);
  const [bildirimBilgi, setBildirimBilgi] = useState<string | null>(null);
  const [bildirimIslemId, setBildirimIslemId] = useState<number | null>(null);
  const yukleyiciRef = useRef<ReturnType<typeof genelBakisYukleyiciOlustur> | null>(
    null,
  );

  const vadesiGelenleriYukle = useCallback(
    async (signal?: AbortSignal) => {
      if (!token || kullanici?.rol !== 'kullanici') return;
      try {
        const liste = await vadesiGelenleriGetir(token, signal);
        setVadesiGelenler(liste);
      } catch (err: unknown) {
        if (err instanceof DOMException && err.name === 'AbortError') return;
      }
    },
    [kullanici?.rol, token],
  );

  useEffect(() => {
    const denetleyici = new AbortController();
    void vadesiGelenleriYukle(denetleyici.signal);
    return () => denetleyici.abort();
  }, [vadesiGelenleriYukle]);

  async function tekrarlayanBildirimOnayla(kayit: VadesiGelenTekrarlayan) {
    if (!token || bildirimIslemId !== null) return;
    setBildirimHata(null);
    setBildirimBilgi(null);
    setBildirimIslemId(kayit.sablonId);
    try {
      const sonuc = await tekrarlayanOnayla(
        kayit.sablonId,
        kayit.donem,
        token,
      );
      setBildirimBilgi(sonuc.mesaj);
      await Promise.all([
        vadesiGelenleriYukle(),
        yukleyiciRef.current?.yukle(seciliAy),
      ]);
    } catch (err: unknown) {
      setBildirimHata(
        err instanceof ApiHatasi ? err.message : 'İşlem onaylanamadı.',
      );
    } finally {
      setBildirimIslemId(null);
    }
  }

  async function tekrarlayanBildirimAtla(kayit: VadesiGelenTekrarlayan) {
    if (!token || bildirimIslemId !== null) return;
    setBildirimHata(null);
    setBildirimBilgi(null);
    setBildirimIslemId(kayit.sablonId);
    try {
      const sonuc = await tekrarlayanAtla(
        kayit.sablonId,
        kayit.donem,
        token,
      );
      setBildirimBilgi(sonuc.mesaj);
      await vadesiGelenleriYukle();
    } catch (err: unknown) {
      setBildirimHata(
        err instanceof ApiHatasi ? err.message : 'Dönem atlanamadı.',
      );
    } finally {
      setBildirimIslemId(null);
    }
  }

  useEffect(() => {
    if (!token || kullanici?.rol !== 'kullanici') {
      yukleyiciRef.current = null;
      return;
    }
    const yukleyici = genelBakisYukleyiciOlustur(
      (ay, signal) => genelBakisGetir(ay, token, signal),
      setDurum,
    );
    yukleyiciRef.current = yukleyici;
    return () => {
      yukleyici.durdur();
      if (yukleyiciRef.current === yukleyici) {
        yukleyiciRef.current = null;
      }
    };
  }, [kullanici?.rol, token]);

  useEffect(() => {
    if (!token || kullanici?.rol !== 'kullanici') return;
    void yukleyiciRef.current?.yukle(seciliAy);
  }, [kullanici?.rol, seciliAy, token]);

  const veri = durum.veri;

  if (kullanici?.rol === 'yonetici') {
    return <Navigate to="/yonetim" replace />;
  }

  return (
    <div className="sayfa-izgarasi">
      <section className="kart">
        <div className="genel-bakis-ust-bilgi">
          <h1>Genel Bakış</h1>
          <p className="bilgi">
            Hoş geldiniz, <strong>{kullanici?.ad} {kullanici?.soyad}</strong>.
            Seçili döneme ait gelir-gider dengenizi, harcama dağılımınızı ve
            güncel hesap bakiyelerinizi bu ekrandan izleyebilirsiniz.
          </p>
        </div>

        <div className="genel-bakis-arac-cubugu">
          <div className="eylem-grubu">
            <Link
              to="/islemler/yeni?tur=gelir"
              className="baglanti-dugme dugme-basari"
            >
              + Gelir Ekle
            </Link>
            <Link to="/islemler/yeni?tur=gider" className="baglanti-dugme">
              + Gider Ekle
            </Link>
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

      {(vadesiGelenler.length > 0 || bildirimBilgi || bildirimHata) && (
        <section className="kart">
          <div className="sekme-satiri">
            <h2>
              Vadesi Gelen Tekrarlayan İşlemler ({vadesiGelenler.length})
            </h2>
            <Link to="/tekrarlayan-islemler" className="dugme-ikincil">
              Tümünü Yönet
            </Link>
          </div>
          <HataMesaji mesaj={bildirimHata} />
          {bildirimBilgi && (
            <div className="basari-kutusu" role="status">
              {bildirimBilgi}
            </div>
          )}
          <div className="hesap-listesi">
            {vadesiGelenler.map((kayit) => (
              <article key={kayit.sablonId} className="alt-kart">
                <div className="sekme-satiri">
                  <strong>{kayit.aciklama}</strong>
                  <span className="rozet rozet-uyari">{kayit.donem}</span>
                </div>
                <p className="bilgi">
                  {kayit.vadeTarihi} · {kayit.hesapAdi} · {kayit.kategoriAdi} ·{' '}
                  <strong>{tlBicimle(kayit.tutarKurus)}</strong>
                </p>
                {kayit.engelNedeni && (
                  <p className="uyari-metni">{kayit.engelNedeni}</p>
                )}
                <div className="eylem-grubu" style={{ marginTop: '0.5rem' }}>
                  <button
                    type="button"
                    className="dugme-ana"
                    disabled={
                      !kayit.onaylanabilirMi || bildirimIslemId !== null
                    }
                    onClick={() => void tekrarlayanBildirimOnayla(kayit)}
                  >
                    {bildirimIslemId === kayit.sablonId
                      ? 'İşleniyor…'
                      : `Onayla (${kayit.donem})`}
                  </button>
                  <button
                    type="button"
                    className="dugme-ikincil"
                    disabled={
                      !kayit.atlanabilirMi || bildirimIslemId !== null
                    }
                    onClick={() => void tekrarlayanBildirimAtla(kayit)}
                  >
                    Bu Dönemi Atla
                  </button>
                </div>
              </article>
            ))}
          </div>
        </section>
      )}

      {!durum.yukleniyor && durum.hata && (
        <section className="kart">
          <HataMesaji mesaj={durum.hata} />
          <div style={{ marginTop: '0.75rem' }}>
            <button
              type="button"
              className="dugme-ana"
              onClick={() => void yukleyiciRef.current?.yukle(seciliAy)}
            >
              Tekrar Dene
            </button>
          </div>
        </section>
      )}

      {durum.yukleniyor ? (
        <section className="kart">
          <Yukleniyor mesaj={`${seciliAy} ayı verileri yükleniyor…`} />
        </section>
      ) : (
        !durum.hata &&
        veri &&
        veri.ay === seciliAy && (
          <>
            <div className="iki-sutun-izgara">
              <section className="kart">
                <h2>Seçili Ay Özeti ({veri.ay})</h2>
                <dl className="durum-listesi">
                  <div>
                    <dt>Aylık Gelir</dt>
                    <dd className="metin-basari">
                      {tlBicimle(veri.aylikRapor.toplamGelirKurus)}
                    </dd>
                  </div>
                  <div>
                    <dt>Aylık Gider</dt>
                    <dd className="metin-tehlike">
                      {tlBicimle(veri.aylikRapor.toplamGiderKurus)}
                    </dd>
                  </div>
                  <div>
                    <dt>Dönem Neti</dt>
                    <dd
                      className={
                        veri.aylikRapor.netKurus < 0
                          ? 'metin-tehlike'
                          : 'metin-basari'
                      }
                    >
                      {tlBicimle(veri.aylikRapor.netKurus)}
                    </dd>
                  </div>
                </dl>
                <p className="bilgi alt-not">
                  Kredi kartı ödemeleri gider toplamına ikinci kez eklenmez;
                  dönem faizleri ayrı <strong>&quot;Kredi Faizi&quot;</strong>{' '}
                  kalemi olarak sayılır.
                </p>
              </section>

              <section className="kart">
                <h2>Güncel Varlık ve Borç Durumu</h2>
                <dl className="durum-listesi">
                  <div>
                    <dt>Nakit / Banka Toplamı</dt>
                    <dd
                      className={
                        veri.hesapOzeti.nakitBankaToplamKurus < 0
                          ? 'metin-tehlike'
                          : ''
                      }
                    >
                      {tlBicimle(veri.hesapOzeti.nakitBankaToplamKurus)}
                    </dd>
                  </div>
                  <div>
                    <dt>Kredi Kartı Borcu</dt>
                    <dd
                      className={
                        veri.hesapOzeti.krediBorcuKurus > 0
                          ? 'metin-tehlike'
                          : ''
                      }
                    >
                      {tlBicimle(veri.hesapOzeti.krediBorcuKurus)}
                    </dd>
                  </div>
                  <div>
                    <dt>Borç Düşülmüş Net Bakiye</dt>
                    <dd
                      className={
                        veri.hesapOzeti.netBakiyeKurus < 0
                          ? 'metin-tehlike'
                          : 'metin-basari'
                      }
                    >
                      {tlBicimle(veri.hesapOzeti.netBakiyeKurus)}
                    </dd>
                  </div>
                </dl>
                {veri.hesapOzeti.eksiBakiyeBorcKurus > 0 && (
                  <p className="bilgi alt-not metin-tehlike">
                    Nakit/banka eksi bakiye borcu:{' '}
                    <strong>
                      {tlBicimle(veri.hesapOzeti.eksiBakiyeBorcKurus)}
                    </strong>{' '}
                    (Nakit/Banka toplamına ve net bakiyeye yalnızca bir kez
                    yansıtılmıştır).
                  </p>
                )}
              </section>
            </div>

            <section className="kart">
              <div className="sekme-satiri">
                <h2>Kategori Bazında Harcama Dağılımı ({veri.ay})</h2>
                <Link
                  to={`/butceler?ay=${veri.ay}`}
                  className="dugme-ikincil baglanti-ikincil"
                >
                  Bütçeleri Yönet
                </Link>
              </div>
              <KategoriDagilimGrafigi
                kategoriler={veri.aylikRapor.kategoriler}
              />
            </section>

            <section className="kart butce-kompakt-kart">
              <div className="butce-kompakt-ust">
                <h2 className="butce-kompakt-baslik-ana">
                  Aylık Bütçe Durumu ({veri.ay})
                </h2>
                <Link
                  to={`/butceler?ay=${veri.ay}`}
                  className="butce-kompakt-baglanti"
                >
                  Bütçeleri Yönet →
                </Link>
              </div>
              {veri.butceler.length === 0 ? (
                <p className="bilgi butce-kompakt-bos">
                  Seçili ay için tanımlanmış gider bütçesi bulunmuyor.{' '}
                  <Link to={`/butceler?ay=${veri.ay}`}>
                    Gider kategorisine bütçe ekleyin
                  </Link>
                  .
                </p>
              ) : (
                <ul className="butce-kompakt-izgara">
                  {veri.butceler.map((b) => (
                    <li key={b.id} className="butce-kompakt-oge">
                      <div className="butce-kompakt-baslik">
                        <div>
                          <strong>{b.kategoriAdi}</strong>
                          {b.kategoriArsivliMi && (
                            <span className="rozet rozet-uyari">Arşivli</span>
                          )}
                        </div>
                        <span className="bilgi">
                          Kalan: {tlBicimle(b.kalanKurus)}
                        </span>
                      </div>
                      <ButceCubugu
                        harcanan={b.harcananKurus}
                        sinir={b.sinirKurus}
                      />
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <div className="iki-sutun-izgara hesap-islem-izgara">
              <section className="kart">
                <div className="sekme-satiri">
                  <h2>Aktif Hesaplar ({veri.hesaplar.length})</h2>
                  <Link
                    to="/hesaplar"
                    className="dugme-ikincil baglanti-ikincil"
                  >
                    Hesapları Yönet
                  </Link>
                </div>
                {veri.hesaplar.length === 0 ? (
                  <p className="bilgi">
                    Aktif finans hesabınız yok.{' '}
                    <Link to="/hesaplar">Hesaplar</Link> sayfasından hesap
                    ekleyin.
                  </p>
                ) : (
                  <ul className="liste-kutusu">
                    {veri.hesaplar.map((hesap) => (
                      <li key={hesap.id} className="liste-ogesi">
                        <div>
                          <strong>{hesap.ad}</strong>{' '}
                          <span className="rozet">
                            {hesap.tur === 'kredi'
                              ? 'Kredi Kartı'
                              : hesap.tur === 'banka'
                                ? 'Banka'
                                : 'Nakit'}
                          </span>
                          {hesap.eksiBakiyeMi && (
                            <span className="rozet rozet-tehlike">
                              Eksi Bakiye
                            </span>
                          )}
                          {hesap.tur === 'kredi' &&
                            hesap.krediLimitiKurus !== null && (
                              <div className="bilgi">
                                Limit: {tlBicimle(hesap.krediLimitiKurus)} ·
                                Kullanım: %{hesap.krediKullanimYuzdesi ?? 0}{' '}
                                ·{' '}
                                <Link
                                  to={`/kredi-kartlari?hesapId=${hesap.id}`}
                                >
                                  Ekstre / Ödeme
                                </Link>
                              </div>
                            )}
                        </div>
                        <strong
                          className={
                            hesap.tur === 'kredi'
                              ? hesap.borcKurus > 0
                                ? 'metin-tehlike'
                                : ''
                              : hesap.eksiBakiyeMi
                                ? 'metin-tehlike'
                                : ''
                          }
                        >
                          {hesap.tur === 'kredi'
                            ? `Borç: ${tlBicimle(hesap.borcKurus)}`
                            : tlBicimle(hesap.guncelBakiyeKurus)}
                        </strong>
                      </li>
                    ))}
                  </ul>
                )}
              </section>

              <section className="kart son-islemler-karti">
                <div className="sekme-satiri">
                  <h2>Son İşlemler ({veri.ay})</h2>
                  <Link
                    to="/islemler"
                    className="dugme-ikincil baglanti-ikincil"
                  >
                    Tüm İşlemler
                  </Link>
                </div>
                {veri.sonIslemler.length === 0 ? (
                  <p className="bilgi">
                    Seçili aya ait işlem kaydı bulunmuyor. Yukarıdaki kısa
                    yollardan gelir veya gider ekleyebilirsiniz.
                  </p>
                ) : (
                  <div
                    className="son-islemler-kaydirma"
                    tabIndex={0}
                    aria-label="Son işlemler listesi"
                  >
                    <ul className="liste-kutusu">
                      {veri.sonIslemler.map((islem) => (
                        <li key={islem.id} className="liste-ogesi">
                          <div>
                            <div>
                              <strong>{islem.tarih}</strong> ·{' '}
                              <span
                                className={
                                  islem.kategoriSilindiMi ||
                                  islem.tur === 'kredi_faizi'
                                    ? 'rozet rozet-uyari'
                                    : 'rozet'
                                }
                              >
                                {islem.kategoriAdi}
                              </span>
                              {islem.eksiBakiyeUyari && (
                                <span className="rozet rozet-tehlike">
                                  Eksi Bakiye
                                </span>
                              )}
                              {islem.asgariAltiUyari && (
                                <span className="rozet rozet-uyari">
                                  Asgari Altı
                                </span>
                              )}
                            </div>
                            <div className="bilgi">
                              {islem.hesapAdi} —{' '}
                              {islem.aciklama || 'Açıklama yok'}
                            </div>
                          </div>
                          <strong
                            className={
                              islem.tur === 'gelir'
                                ? 'metin-basari'
                                : islem.tur === 'kredi_odemesi'
                                  ? 'bilgi'
                                  : 'metin-tehlike'
                            }
                          >
                            {islem.tur === 'gelir' ? '+' : '-'}
                            {tlBicimle(islem.tutarKurus)}
                          </strong>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </section>
            </div>
          </>
        )
      )}
    </div>
  );
}
