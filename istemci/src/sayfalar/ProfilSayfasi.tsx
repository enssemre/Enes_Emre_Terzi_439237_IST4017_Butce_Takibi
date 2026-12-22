import { useEffect, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router';
import { ApiHatasi } from '../api/istemci.ts';
import {
  profiliGuncelle,
  profiliSil,
  sifreyiDegistir,
} from '../api/profil.ts';
import { HataMesaji } from '../bilesenler/HataMesaji.tsx';
import { useOturum } from '../hooks/useOturum.ts';

const KULLANICI_ADI_DESENI = /^[a-zA-Z0-9_.-]+$/;

function utf8BaytUzunlugu(metin: string): number {
  return new TextEncoder().encode(metin).length;
}

export function ProfilSayfasi() {
  const { kullanici, token, kullaniciyiGuncelle, cikisYap } = useOturum();
  const yonlendir = useNavigate();

  const [ad, setAd] = useState(kullanici?.ad ?? '');
  const [soyad, setSoyad] = useState(kullanici?.soyad ?? '');
  const [kullaniciAdi, setKullaniciAdi] = useState(
    kullanici?.kullaniciAdi ?? '',
  );
  const [profilMesaj, setProfilMesaj] = useState<string | null>(null);
  const [profilHata, setProfilHata] = useState<string | null>(null);
  const [profilKaydediliyor, setProfilKaydediliyor] = useState(false);

  const [mevcutSifre, setMevcutSifre] = useState('');
  const [yeniSifre, setYeniSifre] = useState('');
  const [yeniSifreTekrar, setYeniSifreTekrar] = useState('');
  const [sifreMesaj, setSifreMesaj] = useState<string | null>(null);
  const [sifreHata, setSifreHata] = useState<string | null>(null);
  const [sifreKaydediliyor, setSifreKaydediliyor] = useState(false);

  const [silmeOnayMetni, setSilmeOnayMetni] = useState('');
  const [silmeHata, setSilmeHata] = useState<string | null>(null);
  const [siliniyor, setSiliniyor] = useState(false);

  useEffect(() => {
    if (!kullanici) return;
    setAd(kullanici.ad);
    setSoyad(kullanici.soyad);
    setKullaniciAdi(kullanici.kullaniciAdi);
  }, [kullanici?.ad, kullanici?.soyad, kullanici?.kullaniciAdi]);

  if (kullanici === null || token === null) {
    return null;
  }

  const yoneticiMi = kullanici.rol === 'yonetici';
  const rolEtiketi = yoneticiMi ? 'Yönetici' : 'Standart Kullanıcı';
  const silmeOnayiEslesiyor = silmeOnayMetni.trim() === kullanici.kullaniciAdi;

  async function profilFormGonder(e: FormEvent) {
    e.preventDefault();
    if (profilKaydediliyor) return;
    setProfilHata(null);
    setProfilMesaj(null);

    const temizAd = ad.trim();
    const temizSoyad = soyad.trim();
    const temizKullaniciAdi = kullaniciAdi.trim();

    if (!temizAd || temizAd.length > 80) {
      setProfilHata('Ad alanı boş olamaz ve en fazla 80 karakter olabilir.');
      return;
    }
    if (!temizSoyad || temizSoyad.length > 80) {
      setProfilHata('Soyad alanı boş olamaz ve en fazla 80 karakter olabilir.');
      return;
    }
    if (temizKullaniciAdi.length < 3 || temizKullaniciAdi.length > 50) {
      setProfilHata('Kullanıcı adı 3 ile 50 karakter arasında olmalıdır.');
      return;
    }
    if (!KULLANICI_ADI_DESENI.test(temizKullaniciAdi)) {
      setProfilHata(
        'Kullanıcı adı yalnızca harf, rakam ve . _ - karakterlerini içerebilir.',
      );
      return;
    }

    setProfilKaydediliyor(true);
    try {
      const guncel = await profiliGuncelle(
        {
          ad: temizAd,
          soyad: temizSoyad,
          kullaniciAdi: temizKullaniciAdi,
        },
        token!,
      );
      kullaniciyiGuncelle(guncel);
      setProfilMesaj('Profil bilgileriniz güncellendi.');
    } catch (err: unknown) {
      setProfilHata(
        err instanceof ApiHatasi ? err.message : 'Profil güncellenemedi.',
      );
    } finally {
      setProfilKaydediliyor(false);
    }
  }

  async function sifreFormGonder(e: FormEvent) {
    e.preventDefault();
    if (sifreKaydediliyor) return;
    setSifreHata(null);
    setSifreMesaj(null);

    if (mevcutSifre.length < 1 || mevcutSifre.length > 72) {
      setSifreHata('Mevcut şifrenizi girin (en fazla 72 karakter).');
      return;
    }
    if (yeniSifre.length < 8) {
      setSifreHata('Yeni şifre en az 8 karakter olmalıdır.');
      return;
    }
    if (yeniSifre.length > 72 || utf8BaytUzunlugu(yeniSifre) > 72) {
      setSifreHata('Yeni şifre en fazla 72 karakter ve 72 UTF-8 bayt olabilir.');
      return;
    }
    if (yeniSifre !== yeniSifreTekrar) {
      setSifreHata('Yeni şifre alanları birbiriyle eşleşmiyor.');
      return;
    }

    setSifreKaydediliyor(true);
    try {
      const yanit = await sifreyiDegistir({ mevcutSifre, yeniSifre }, token!);
      setMevcutSifre('');
      setYeniSifre('');
      setYeniSifreTekrar('');
      setSifreMesaj(yanit.mesaj);
    } catch (err: unknown) {
      setSifreHata(
        err instanceof ApiHatasi ? err.message : 'Şifre değiştirilemedi.',
      );
    } finally {
      setSifreKaydediliyor(false);
    }
  }

  async function profilKaliciSil() {
    if (siliniyor) return;
    setSilmeHata(null);
    if (!silmeOnayiEslesiyor) {
      setSilmeHata('Onay için kendi kullanıcı adınızı birebir yazın.');
      return;
    }
    setSiliniyor(true);
    try {
      await profiliSil(token!);
      cikisYap();
      yonlendir('/giris');
    } catch (err: unknown) {
      setSilmeHata(
        err instanceof ApiHatasi ? err.message : 'Profil silinemedi.',
      );
    } finally {
      setSiliniyor(false);
    }
  }

  return (
    <div className="sayfa-izgarasi">
      <section className="kart">
        <div className="islem-sayfa-ust">
          <div>
            <h1>Profil ve Güvenlik</h1>
            <p className="bilgi">
              Kişisel hesap bilgilerinizi, giriş şifrenizi ve profil güvenlik
              ayarlarınızı bu ekrandan yönetebilirsiniz.
            </p>
          </div>
          <span
            className={`rozet profil-rol-rozeti ${yoneticiMi ? 'rozet-bilgi' : 'rozet-basari'}`}
          >
            {rolEtiketi}
          </span>
        </div>

        <dl
          className={`hesap-ozet-izgara profil-ozet-izgara ${
            yoneticiMi ? 'uc-kutu' : ''
          }`}
        >
          <div className="hesap-ozet-kutu">
            <dt>Ad Soyad</dt>
            <dd className="profil-ozet-deger">
              {kullanici.ad} {kullanici.soyad}
            </dd>
          </div>
          <div className="hesap-ozet-kutu">
            <dt>Kullanıcı Adı</dt>
            <dd className="profil-ozet-deger">@{kullanici.kullaniciAdi}</dd>
          </div>
          <div className="hesap-ozet-kutu">
            <dt>Hesap Rolü</dt>
            <dd className="profil-ozet-deger">{rolEtiketi}</dd>
          </div>
          {!yoneticiMi && (
            <div className="hesap-ozet-kutu">
              <dt>Aktif Finans Hesabı</dt>
              <dd>{kullanici.aktifHesapSayisi}</dd>
            </div>
          )}
        </dl>
      </section>

      <div className="profil-ana-izgara">
        <section className="kart" aria-labelledby="profil-bilgi-baslik">
          <div className="islem-baslik-satiri">
            <h2 id="profil-bilgi-baslik">Kişisel Bilgiler</h2>
          </div>
          <p className="bilgi">
            Kayıt bilgilerinizi güncelleyebilirsiniz. Bu uygulamada e-posta
            adresi toplanmaz.
          </p>

          {(profilHata || profilMesaj) && (
            <div className="islem-bildirim-alani">
              <HataMesaji mesaj={profilHata} />
              {profilMesaj && (
                <div className="basari-kutusu" role="status">
                  {profilMesaj}
                </div>
              )}
            </div>
          )}

          <form className="hesap-form-kutu" onSubmit={profilFormGonder}>
            <label className="islem-filtre-alan">
              <span>Ad</span>
              <input
                type="text"
                value={ad}
                onChange={(e) => setAd(e.target.value)}
                maxLength={80}
                disabled={profilKaydediliyor}
                required
              />
            </label>
            <label className="islem-filtre-alan">
              <span>Soyad</span>
              <input
                type="text"
                value={soyad}
                onChange={(e) => setSoyad(e.target.value)}
                maxLength={80}
                disabled={profilKaydediliyor}
                required
              />
            </label>
            <label className="islem-filtre-alan">
              <span>Kullanıcı Adı</span>
              <input
                type="text"
                value={kullaniciAdi}
                onChange={(e) => setKullaniciAdi(e.target.value)}
                required
                minLength={3}
                maxLength={50}
                pattern="^[a-zA-Z0-9_.-]+$"
                disabled={profilKaydediliyor}
              />
              <small className="bilgi">
                3–50 karakter; yalnızca harf, rakam ve . _ - kullanılabilir.
              </small>
            </label>
            <div>
              <button
                type="submit"
                className="dugme-ana"
                disabled={profilKaydediliyor}
              >
                {profilKaydediliyor ? 'Kaydediliyor…' : 'Bilgileri Güncelle'}
              </button>
            </div>
          </form>
        </section>

        <section className="kart" aria-labelledby="profil-sifre-baslik">
          <div className="islem-baslik-satiri">
            <h2 id="profil-sifre-baslik">Şifre Değiştir</h2>
          </div>
          <p className="bilgi">
            Yeni şifreniz en az 8 karakter ve en fazla 72 UTF-8 bayt
            uzunluğunda olmalıdır.
          </p>

          {(sifreHata || sifreMesaj) && (
            <div className="islem-bildirim-alani">
              <HataMesaji mesaj={sifreHata} />
              {sifreMesaj && (
                <div className="basari-kutusu" role="status">
                  {sifreMesaj}
                </div>
              )}
            </div>
          )}

          <form className="hesap-form-kutu" onSubmit={sifreFormGonder}>
            <label className="islem-filtre-alan">
              <span>Mevcut Şifre</span>
              <input
                type="password"
                value={mevcutSifre}
                onChange={(e) => setMevcutSifre(e.target.value)}
                required
                maxLength={72}
                autoComplete="current-password"
                disabled={sifreKaydediliyor}
              />
            </label>
            <label className="islem-filtre-alan">
              <span>Yeni Şifre</span>
              <input
                type="password"
                value={yeniSifre}
                onChange={(e) => setYeniSifre(e.target.value)}
                required
                minLength={8}
                maxLength={72}
                autoComplete="new-password"
                disabled={sifreKaydediliyor}
              />
            </label>
            <label className="islem-filtre-alan">
              <span>Yeni Şifre (Tekrar)</span>
              <input
                type="password"
                value={yeniSifreTekrar}
                onChange={(e) => setYeniSifreTekrar(e.target.value)}
                required
                minLength={8}
                maxLength={72}
                autoComplete="new-password"
                disabled={sifreKaydediliyor}
              />
            </label>
            <div>
              <button
                type="submit"
                className="dugme-ana"
                disabled={sifreKaydediliyor}
              >
                {sifreKaydediliyor ? 'Güncelleniyor…' : 'Şifreyi Güncelle'}
              </button>
            </div>
          </form>
        </section>
      </div>

      {!yoneticiMi && (
        <section
          className="kart tehlike-karti"
          aria-labelledby="profil-silme-baslik"
        >
          <div className="islem-baslik-satiri">
            <h2 id="profil-silme-baslik">Kullanıcı Profilini Kalıcı Sil</h2>
            <span className="rozet rozet-tehlike">E1 Uygulama Yorumu</span>
          </div>

          <ul className="profil-silme-sonuclar">
            <li>
              Kullanıcı profilinizle birlikte tüm finans hesaplarınız, kişisel
              kategorileriniz, işlemleriniz, bütçeleriniz, kredi kartı
              ekstreleriniz ve tekrarlayan işlem şablonlarınız{' '}
              <strong>30 günlük arşiv beklenmeden anında kalıcı silinir</strong>
              . Bu işlem geri alınamaz.
            </li>
            <li>
              Bu davranış, PDF E1’deki “hesap silinince tüm verinin silinmesi”
              maddesine ilişkin <strong>uygulama yorumu</strong> olarak
              uygulanır; tekil finans hesabı veya kategori silmedeki 30 günlük
              arşiv kuralından ayrıdır.
            </li>
            <li>
              Diğer kullanıcıların kayıtları ve ortak varsayılan kategoriler bu
              işlemden etkilenmez.
            </li>
          </ul>

          <HataMesaji mesaj={silmeHata} />

          <div className="profil-silme-eylem">
            <label className="islem-filtre-alan profil-silme-onay">
              <span>
                Silmeyi onaylamak için kullanıcı adınızı birebir yazın:{' '}
                <strong>{kullanici.kullaniciAdi}</strong>
              </span>
              <input
                type="text"
                value={silmeOnayMetni}
                onChange={(e) => setSilmeOnayMetni(e.target.value)}
                placeholder={kullanici.kullaniciAdi}
                autoComplete="off"
                disabled={siliniyor}
              />
            </label>
            <button
              type="button"
              className="dugme-tehlike"
              disabled={siliniyor || !silmeOnayiEslesiyor}
              onClick={profilKaliciSil}
            >
              {siliniyor
                ? 'Siliniyor…'
                : 'Profilimi ve Tüm Verilerimi Kalıcı Sil'}
            </button>
          </div>
        </section>
      )}
    </div>
  );
}
