import { useCallback, useEffect, useState } from 'react';
import { hesaplariGetir } from '../api/hesaplar.ts';
import { ApiHatasi } from '../api/istemci.ts';
import { kategorileriGetir } from '../api/kategoriler.ts';
import {
  tekrarlayanAtla,
  tekrarlayanDurumGuncelle,
  tekrarlayanGuncelle,
  tekrarlayanlariGetir,
  tekrarlayanOlustur,
  tekrarlayanOnayla,
  tekrarlayanSil,
  vadesiGelenleriGetir,
} from '../api/tekrarlayanlar.ts';
import { HataMesaji } from '../bilesenler/HataMesaji.tsx';
import { TekrarlayanFormu } from '../bilesenler/TekrarlayanFormu.tsx';
import { Yukleniyor } from '../bilesenler/Yukleniyor.tsx';
import { useOturum } from '../hooks/useOturum.ts';
import type {
  Hesap,
  Kategori,
  TekrarlayanFormGirdi,
  TekrarlayanIslem,
  VadesiGelenTekrarlayan,
} from '../tipler.ts';
import { tlBicimle } from '../yardimcilar/paraFormat.ts';

export function TekrarlayanIslemlerSayfasi() {
  const { token } = useOturum();

  const [durumFiltre, setDurumFiltre] = useState<'tumu' | 'aktif' | 'pasif'>(
    'tumu',
  );
  const [sablonlar, setSablonlar] = useState<TekrarlayanIslem[]>([]);
  const [vadesiGelenler, setVadesiGelenler] = useState<
    VadesiGelenTekrarlayan[]
  >([]);
  const [hesaplar, setHesaplar] = useState<Hesap[]>([]);
  const [kategoriler, setKategoriler] = useState<Kategori[]>([]);
  const [duzenlenen, setDuzenlenen] = useState<TekrarlayanIslem | null>(null);

  const [yukleniyor, setYukleniyor] = useState(true);
  const [kaydetYukleniyor, setKaydetYukleniyor] = useState(false);
  const [islemSuruyor, setIslemSuruyor] = useState<number | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [bilgiMesaji, setBilgiMesaji] = useState<string | null>(null);

  const verileriYukle = useCallback(
    async (signal?: AbortSignal) => {
      if (!token) return;
      setYukleniyor(true);
      try {
        const [
          sablonListesi,
          bekleyenListesi,
          hesapListesi,
          kategoriListesi,
        ] = await Promise.all([
          tekrarlayanlariGetir(token, durumFiltre, signal),
          vadesiGelenleriGetir(token, signal),
          hesaplariGetir(token, 'aktif', signal),
          kategorileriGetir(token, 'aktif', undefined, signal),
        ]);
        setSablonlar(sablonListesi);
        setVadesiGelenler(bekleyenListesi);
        setHesaplar(hesapListesi);
        setKategoriler(kategoriListesi);
        setHata(null);
      } catch (err: unknown) {
        if (err instanceof DOMException && err.name === 'AbortError') return;
        setHata(
          err instanceof ApiHatasi
            ? err.message
            : 'Tekrarlayan işlemler yüklenemedi.',
        );
      } finally {
        setYukleniyor(false);
      }
    },
    [durumFiltre, token],
  );

  useEffect(() => {
    const denetleyici = new AbortController();
    void verileriYukle(denetleyici.signal);
    return () => denetleyici.abort();
  }, [verileriYukle]);

  async function sablonKaydet(girdi: TekrarlayanFormGirdi) {
    if (!token) return;
    setHata(null);
    setBilgiMesaji(null);
    setKaydetYukleniyor(true);
    try {
      if (duzenlenen) {
        await tekrarlayanGuncelle(duzenlenen.id, girdi, token);
        setBilgiMesaji('Tekrarlayan işlem şablonu güncellendi.');
        setDuzenlenen(null);
      } else {
        await tekrarlayanOlustur(
          {
            ...girdi,
            baslangicTarihi:
              girdi.baslangicTarihi ?? new Date().toISOString().slice(0, 10),
          },
          token,
        );
        setBilgiMesaji('Yeni tekrarlayan işlem şablonu eklendi.');
      }
      await verileriYukle();
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi
          ? err.message
          : 'Tekrarlayan şablon kaydedilemedi.',
      );
    } finally {
      setKaydetYukleniyor(false);
    }
  }

  async function onaylaIslem(kayit: VadesiGelenTekrarlayan) {
    if (!token || islemSuruyor !== null) return;
    setHata(null);
    setBilgiMesaji(null);
    setIslemSuruyor(kayit.sablonId);
    try {
      const sonuc = await tekrarlayanOnayla(
        kayit.sablonId,
        kayit.donem,
        token,
      );
      setBilgiMesaji(sonuc.mesaj);
      await verileriYukle();
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi
          ? err.message
          : 'Tekrarlayan işlem onaylanamadı.',
      );
    } finally {
      setIslemSuruyor(null);
    }
  }

  async function atlaIslem(kayit: VadesiGelenTekrarlayan) {
    if (!token || islemSuruyor !== null) return;
    setHata(null);
    setBilgiMesaji(null);
    setIslemSuruyor(kayit.sablonId);
    try {
      const sonuc = await tekrarlayanAtla(
        kayit.sablonId,
        kayit.donem,
        token,
      );
      setBilgiMesaji(sonuc.mesaj);
      await verileriYukle();
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi ? err.message : 'Dönem atlanamadı.',
      );
    } finally {
      setIslemSuruyor(null);
    }
  }

  async function durumDegistir(sablon: TekrarlayanIslem) {
    if (!token) return;
    setHata(null);
    setBilgiMesaji(null);
    try {
      await tekrarlayanDurumGuncelle(sablon.id, !sablon.aktifMi, token);
      await verileriYukle();
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi
          ? err.message
          : 'Şablon durumu güncellenemedi.',
      );
    }
  }

  async function silIslem(sablonId: number) {
    if (!token) return;
    setHata(null);
    setBilgiMesaji(null);
    try {
      await tekrarlayanSil(sablonId, token);
      if (duzenlenen?.id === sablonId) {
        setDuzenlenen(null);
      }
      setBilgiMesaji('Tekrarlayan şablon silindi; geçmiş işlemler korundu.');
      await verileriYukle();
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi ? err.message : 'Şablon silinemedi.',
      );
    }
  }

  return (
    <div className="sayfa-izgarasi">
      <section className="kart">
        <div className="sekme-satiri">
          <div>
            <h1>Tekrarlayan İşlemler (E5)</h1>
            <p className="bilgi">
              Kira, abonelik veya düzenli gelir şablonları vadesi geldiğinde
              onayınıza sunulur. Yalnızca siz onaylayınca işlem kayda geçer;
              gerektiğinde ödeme kaynağını değiştirebilir veya dönemi
              atlayabilirsiniz.
            </p>
          </div>
        </div>

        <HataMesaji mesaj={hata} />
        {bilgiMesaji && (
          <div className="basari-kutusu" role="status">
            {bilgiMesaji}
          </div>
        )}

        <h2>Onay Bekleyen Bildirimler ({vadesiGelenler.length})</h2>
        {yukleniyor ? (
          <Yukleniyor mesaj="Vadesi gelen işlemler kontrol ediliyor…" />
        ) : vadesiGelenler.length === 0 ? (
          <p className="bilgi">Onay bekleyen vadesi gelmiş işlem bulunmuyor.</p>
        ) : (
          <div className="hesap-listesi" style={{ marginTop: '0.75rem' }}>
            {vadesiGelenler.map((kayit) => (
              <article key={kayit.sablonId} className="alt-kart">
                <div className="sekme-satiri">
                  <strong>{kayit.aciklama}</strong>
                  <span className="rozet rozet-uyari">{kayit.donem}</span>
                </div>
                <p className="bilgi">
                  Vade: {kayit.vadeTarihi} · {kayit.hesapAdi} ·{' '}
                  {kayit.kategoriAdi} ({kayit.kategoriTuru})
                </p>
                <p
                  className={
                    kayit.kategoriTuru === 'gelir'
                      ? 'metin-basari'
                      : 'metin-tehlike'
                  }
                  style={{ fontWeight: 700, fontSize: '1.05rem' }}
                >
                  {tlBicimle(kayit.tutarKurus)}
                </p>
                {kayit.gecikmisDonemSayisi > 1 && (
                  <p className="bilgi">
                    Toplam {kayit.gecikmisDonemSayisi} gecikmiş dönem var; en
                    eski dönem ({kayit.donem}) işleniyor.
                  </p>
                )}
                {kayit.engelNedeni && (
                  <p className="uyari-metni">{kayit.engelNedeni}</p>
                )}
                <div className="eylem-grubu" style={{ marginTop: '0.65rem' }}>
                  <button
                    type="button"
                    className="dugme-ana"
                    disabled={
                      !kayit.onaylanabilirMi || islemSuruyor !== null
                    }
                    onClick={() => void onaylaIslem(kayit)}
                  >
                    {islemSuruyor === kayit.sablonId
                      ? 'İşleniyor…'
                      : `Onayla (${kayit.donem})`}
                  </button>
                  <button
                    type="button"
                    className="dugme-ikincil"
                    disabled={
                      !kayit.atlanabilirMi || islemSuruyor !== null
                    }
                    onClick={() => void atlaIslem(kayit)}
                  >
                    Bu Dönemi Atla
                  </button>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>

      <section className="kart">
        <h2>
          {duzenlenen
            ? `Şablonu Düzenle: ${duzenlenen.aciklama}`
            : 'Yeni Tekrarlayan İşlem Şablonu'}
        </h2>
        <TekrarlayanFormu
          hesaplar={hesaplar}
          kategoriler={kategoriler}
          duzenlenen={duzenlenen}
          kaydetYukleniyor={kaydetYukleniyor}
          onKaydet={sablonKaydet}
          onIptal={() => setDuzenlenen(null)}
        />
      </section>

      <section className="kart">
        <div className="sekme-satiri">
          <h2>Şablonlar ({sablonlar.length})</h2>
          <div className="eylem-grubu">
            {(['tumu', 'aktif', 'pasif'] as const).map((secenek) => (
              <button
                key={secenek}
                type="button"
                className={
                  durumFiltre === secenek ? 'dugme-ana' : 'dugme-ikincil'
                }
                onClick={() => setDurumFiltre(secenek)}
              >
                {secenek === 'tumu'
                  ? 'Tümü'
                  : secenek === 'aktif'
                    ? 'Aktif'
                    : 'Duraklatılan'}
              </button>
            ))}
          </div>
        </div>

        {sablonlar.length === 0 ? (
          <p className="bilgi">Henüz tekrarlayan işlem şablonunuz yok.</p>
        ) : (
          <div className="tablo-kapsayici">
            <table className="rapor-tablo">
              <thead>
                <tr>
                  <th>Açıklama</th>
                  <th>Ödeme Kaynağı</th>
                  <th>Kategori</th>
                  <th>Tutar</th>
                  <th>Sıradaki Vade</th>
                  <th>Durum</th>
                  <th>İşlemler</th>
                </tr>
              </thead>
              <tbody>
                {sablonlar.map((s) => (
                  <tr key={s.id}>
                    <td>
                      <strong>{s.aciklama}</strong>
                      {s.engelNedeni && (
                        <div className="uyari-metni">{s.engelNedeni}</div>
                      )}
                    </td>
                    <td>{s.hesapAdi}</td>
                    <td>
                      {s.kategoriAdi} ({s.kategoriTuru})
                    </td>
                    <td>{tlBicimle(s.tutarKurus)}</td>
                    <td>{s.sonrakiTarih}</td>
                    <td>
                      <span
                        className={
                          s.aktifMi
                            ? 'rozet rozet-basari'
                            : 'rozet rozet-uyari'
                        }
                      >
                        {s.aktifMi ? 'Aktif' : 'Duraklatıldı'}
                      </span>
                    </td>
                    <td>
                      <div className="eylem-grubu">
                        <button
                          type="button"
                          className="dugme-ikincil"
                          disabled={s.kategoriArsivliMi}
                          onClick={() => setDuzenlenen(s)}
                        >
                          Düzenle / Kaynak Seç
                        </button>
                        <button
                          type="button"
                          className="dugme-ikincil"
                          disabled={s.kategoriArsivliMi}
                          onClick={() => void durumDegistir(s)}
                        >
                          {s.aktifMi ? 'Duraklat' : 'Etkinleştir'}
                        </button>
                        <button
                          type="button"
                          className="dugme-tehlike"
                          onClick={() => void silIslem(s.id)}
                        >
                          Sil
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
