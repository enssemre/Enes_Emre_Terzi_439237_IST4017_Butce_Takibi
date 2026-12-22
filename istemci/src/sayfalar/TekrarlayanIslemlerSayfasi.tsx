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

function kategoriTuruEtiketi(tur: 'gelir' | 'gider'): string {
  return tur === 'gelir' ? 'Gelir' : 'Gider';
}

function bugunTarih(): string {
  const simdi = new Date();
  const yil = simdi.getFullYear();
  const ay = String(simdi.getMonth() + 1).padStart(2, '0');
  const gun = String(simdi.getDate()).padStart(2, '0');
  return `${yil}-${ay}-${gun}`;
}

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
  const [durumGuncelleniyorId, setDurumGuncelleniyorId] = useState<
    number | null
  >(null);
  const [silmeOnayId, setSilmeOnayId] = useState<number | null>(null);
  const [siliniyorId, setSiliniyorId] = useState<number | null>(null);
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
    if (!token || kaydetYukleniyor) return;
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
            baslangicTarihi: girdi.baslangicTarihi ?? bugunTarih(),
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
    if (!token || durumGuncelleniyorId !== null) return;
    setHata(null);
    setBilgiMesaji(null);
    setDurumGuncelleniyorId(sablon.id);
    try {
      await tekrarlayanDurumGuncelle(sablon.id, !sablon.aktifMi, token);
      await verileriYukle();
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi
          ? err.message
          : 'Şablon durumu güncellenemedi.',
      );
    } finally {
      setDurumGuncelleniyorId(null);
    }
  }

  async function silIslem(sablonId: number) {
    if (!token || siliniyorId !== null) return;
    setHata(null);
    setBilgiMesaji(null);
    setSiliniyorId(sablonId);
    try {
      await tekrarlayanSil(sablonId, token);
      if (duzenlenen?.id === sablonId) {
        setDuzenlenen(null);
      }
      setSilmeOnayId(null);
      setBilgiMesaji('Tekrarlayan şablon silindi; geçmiş işlemler korundu.');
      await verileriYukle();
    } catch (err: unknown) {
      setHata(
        err instanceof ApiHatasi ? err.message : 'Şablon silinemedi.',
      );
    } finally {
      setSiliniyorId(null);
    }
  }

  function duzenleSec(sablon: TekrarlayanIslem) {
    setSilmeOnayId(null);
    setDuzenlenen(sablon);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  return (
    <div className="sayfa-izgarasi">
      <section className="kart">
        <div className="islem-sayfa-ust">
          <div>
            <div className="islem-baslik-satiri">
              <h1>Tekrarlayan İşlemler</h1>
              <span className="rozet">E5</span>
            </div>
            <p className="bilgi">
              Kira, abonelik veya düzenli gelir şablonlarınızı buradan
              oluşturabilir; vadesi gelen dönemleri onaylayabilir ya da
              atlayabilirsiniz.
            </p>
          </div>
        </div>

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
          <div className="basari-kutusu islem-bildirim-bosluk" role="status">
            {bilgiMesaji}
          </div>
        )}

        <div className="tekrarlayan-form-bolumu">
          <h2 className="tekrarlayan-alt-baslik">
            {duzenlenen
              ? `Şablonu Düzenle: ${duzenlenen.aciklama}`
              : 'Tekrarlayan İşlem Oluştur'}
          </h2>
          <TekrarlayanFormu
            hesaplar={hesaplar}
            kategoriler={kategoriler}
            duzenlenen={duzenlenen}
            kaydetYukleniyor={kaydetYukleniyor}
            onKaydet={sablonKaydet}
            onIptal={() => setDuzenlenen(null)}
          />
        </div>
      </section>

      <div className="iki-sutun-izgara tekrarlayan-iki-sutun">
        <section className="kart">
          <div className="tekrarlayan-kart-ust">
            <div className="islem-baslik-satiri">
              <h2 className="tekrarlayan-kart-baslik">Tekrarlayan İşlemler</h2>
              <span className="rozet">{sablonlar.length}</span>
            </div>
            <div
              className="eylem-grubu"
              role="group"
              aria-label="Şablon durum filtresi"
            >
              {(['tumu', 'aktif', 'pasif'] as const).map((secenek) => (
                <button
                  key={secenek}
                  type="button"
                  className={
                    durumFiltre === secenek
                      ? 'dugme-ana dugme-kucuk'
                      : 'dugme-ikincil dugme-kucuk'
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

          {yukleniyor ? (
            <Yukleniyor mesaj="Şablonlar yükleniyor…" />
          ) : sablonlar.length === 0 ? (
            <div className="bos-durum-kutusu" role="status">
              <p className="bilgi">
                {durumFiltre === 'tumu'
                  ? 'Henüz tekrarlayan işlem şablonunuz yok. Yukarıdaki formdan ilk şablonunuzu ekleyebilirsiniz.'
                  : 'Seçilen durum filtresine uygun şablon bulunamadı.'}
              </p>
            </div>
          ) : (
            <ul className="tekrarlayan-kart-listesi">
              {sablonlar.map((s) => {
                const silmeOnayiAcik = silmeOnayId === s.id;
                const buSablonSiliniyor = siliniyorId === s.id;
                const buDurumGuncelleniyor = durumGuncelleniyorId === s.id;

                return (
                  <li key={s.id} className="tekrarlayan-oge-karti">
                    <div className="tekrarlayan-oge-ust">
                      <div className="tekrarlayan-oge-baslik-grubu">
                        <strong>{s.aciklama}</strong>
                        <span
                          className={
                            s.aktifMi
                              ? 'rozet rozet-basari'
                              : 'rozet rozet-uyari'
                          }
                        >
                          {s.aktifMi ? 'Aktif' : 'Duraklatıldı'}
                        </span>
                      </div>
                      <strong
                        className={`tutar-hucresi ${
                          s.kategoriTuru === 'gelir'
                            ? 'metin-basari'
                            : 'metin-tehlike'
                        }`}
                      >
                        {s.kategoriTuru === 'gelir' ? '+' : '-'}
                        {tlBicimle(s.tutarKurus)}
                      </strong>
                    </div>

                    <div className="tekrarlayan-oge-meta">
                      <span
                        className={
                          s.kategoriTuru === 'gelir'
                            ? 'rozet rozet-basari'
                            : 'rozet rozet-tehlike'
                        }
                      >
                        {kategoriTuruEtiketi(s.kategoriTuru)}
                      </span>
                      <span className="rozet">{s.kategoriAdi}</span>
                      {s.kategoriArsivliMi && (
                        <span className="rozet rozet-uyari">
                          Arşivli Kategori
                        </span>
                      )}
                      <span className="bilgi">{s.hesapAdi}</span>
                      <span className="bilgi islem-tarih-hucresi">
                        Sıradaki Vade: {s.sonrakiTarih}
                      </span>
                    </div>

                    {s.engelNedeni && (
                      <p className="uyari-metni">{s.engelNedeni}</p>
                    )}

                    <div className="tekrarlayan-oge-alt">
                      {silmeOnayiAcik ? (
                        <div
                          className="islem-satir-onay"
                          role="group"
                          aria-label="Şablon silme onayı"
                        >
                          <span className="islem-onay-metin">
                            Şablon silinsin mi?
                          </span>
                          <button
                            type="button"
                            className="dugme-tehlike dugme-kucuk"
                            disabled={siliniyorId !== null}
                            onClick={() => void silIslem(s.id)}
                          >
                            {buSablonSiliniyor ? 'Siliniyor…' : 'Evet, Sil'}
                          </button>
                          <button
                            type="button"
                            className="dugme-ikincil dugme-kucuk"
                            disabled={buSablonSiliniyor}
                            onClick={() => setSilmeOnayId(null)}
                          >
                            Vazgeç
                          </button>
                        </div>
                      ) : (
                        <div className="eylem-grubu">
                          <button
                            type="button"
                            className="dugme-ikincil dugme-kucuk"
                            disabled={s.kategoriArsivliMi}
                            onClick={() => duzenleSec(s)}
                          >
                            Düzenle / Kaynak Seç
                          </button>
                          <button
                            type="button"
                            className="dugme-ikincil dugme-kucuk"
                            disabled={
                              s.kategoriArsivliMi ||
                              durumGuncelleniyorId !== null
                            }
                            onClick={() => void durumDegistir(s)}
                          >
                            {buDurumGuncelleniyor
                              ? 'Güncelleniyor…'
                              : s.aktifMi
                                ? 'Duraklat'
                                : 'Etkinleştir'}
                          </button>
                          <button
                            type="button"
                            className="dugme-tehlike dugme-kucuk"
                            disabled={siliniyorId !== null}
                            onClick={() => setSilmeOnayId(s.id)}
                          >
                            Sil
                          </button>
                        </div>
                      )}
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        <section className="kart">
          <div className="tekrarlayan-kart-ust">
            <div className="islem-baslik-satiri">
              <h2 className="tekrarlayan-kart-baslik">Onay Bekleyenler</h2>
              <span
                className={
                  vadesiGelenler.length > 0 ? 'rozet rozet-uyari' : 'rozet'
                }
              >
                {vadesiGelenler.length}
              </span>
            </div>
          </div>

          {yukleniyor ? (
            <Yukleniyor mesaj="Vadesi gelen işlemler kontrol ediliyor…" />
          ) : vadesiGelenler.length === 0 ? (
            <div className="bos-durum-kutusu" role="status">
              <p className="bilgi">
                Onay bekleyen vadesi gelmiş işlem bulunmuyor.
              </p>
            </div>
          ) : (
            <ul className="tekrarlayan-kart-listesi">
              {vadesiGelenler.map((kayit) => (
                <li key={kayit.sablonId} className="tekrarlayan-oge-karti">
                  <div className="tekrarlayan-oge-ust">
                    <div className="tekrarlayan-oge-baslik-grubu">
                      <strong>{kayit.aciklama}</strong>
                      <span className="rozet rozet-uyari">{kayit.donem}</span>
                    </div>
                    <strong
                      className={`tutar-hucresi ${
                        kayit.kategoriTuru === 'gelir'
                          ? 'metin-basari'
                          : 'metin-tehlike'
                      }`}
                    >
                      {kayit.kategoriTuru === 'gelir' ? '+' : '-'}
                      {tlBicimle(kayit.tutarKurus)}
                    </strong>
                  </div>

                  <div className="tekrarlayan-oge-meta">
                    <span
                      className={
                        kayit.kategoriTuru === 'gelir'
                          ? 'rozet rozet-basari'
                          : 'rozet rozet-tehlike'
                      }
                    >
                      {kategoriTuruEtiketi(kayit.kategoriTuru)}
                    </span>
                    <span className="rozet">{kayit.kategoriAdi}</span>
                    <span className="bilgi">{kayit.hesapAdi}</span>
                    <span className="bilgi islem-tarih-hucresi">
                      Vade: {kayit.vadeTarihi}
                    </span>
                  </div>

                  {kayit.gecikmisDonemSayisi > 1 && (
                    <p className="bilgi tekrarlayan-gecikme-notu">
                      Toplam {kayit.gecikmisDonemSayisi} gecikmiş dönem var; en
                      eski dönem ({kayit.donem}) işleniyor.
                    </p>
                  )}
                  {kayit.engelNedeni && (
                    <p className="uyari-metni">{kayit.engelNedeni}</p>
                  )}

                  <div className="tekrarlayan-oge-alt">
                    <div className="eylem-grubu">
                      <button
                        type="button"
                        className="dugme-ana dugme-kucuk"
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
                        className="dugme-ikincil dugme-kucuk"
                        disabled={
                          !kayit.atlanabilirMi || islemSuruyor !== null
                        }
                        onClick={() => void atlaIslem(kayit)}
                      >
                        Bu Dönemi Atla
                      </button>
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
