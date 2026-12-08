import { useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router';
import { ApiHatasi } from '../api/istemci.ts';
import {
  profiliGuncelle,
  profiliSil,
  sifreyiDegistir,
} from '../api/profil.ts';
import { HataMesaji } from '../bilesenler/HataMesaji.tsx';
import { useOturum } from '../hooks/useOturum.ts';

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

  if (kullanici === null || token === null) {
    return null;
  }

  async function profilFormGonder(e: FormEvent) {
    e.preventDefault();
    setProfilHata(null);
    setProfilMesaj(null);
    setProfilKaydediliyor(true);
    try {
      const guncel = await profiliGuncelle(
        {
          ad: ad.trim(),
          soyad: soyad.trim(),
          kullaniciAdi: kullaniciAdi.trim(),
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
    setSifreHata(null);
    setSifreMesaj(null);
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
    setSilmeHata(null);
    if (silmeOnayMetni.trim() !== kullanici!.kullaniciAdi) {
      setSilmeHata('Onay için kendi kullanıcı adınızı eksiksiz yazın.');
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
        <h1>Profil Bilgileri</h1>
        <p className="bilgi">
          Rol: <strong>{kullanici.rol}</strong> · Aktif finans hesabı sayısı:{' '}
          <strong>{kullanici.aktifHesapSayisi}</strong>
        </p>
        <HataMesaji mesaj={profilHata} />
        {profilMesaj && <p className="basari-kutusu">{profilMesaj}</p>}
        <form className="form-yigini" onSubmit={profilFormGonder}>
          <label className="form-alani">
            <span>Ad</span>
            <input
              type="text"
              value={ad}
              onChange={(e) => setAd(e.target.value)}
              required
            />
          </label>
          <label className="form-alani">
            <span>Soyad</span>
            <input
              type="text"
              value={soyad}
              onChange={(e) => setSoyad(e.target.value)}
              required
            />
          </label>
          <label className="form-alani">
            <span>Kullanıcı Adı</span>
            <input
              type="text"
              value={kullaniciAdi}
              onChange={(e) => setKullaniciAdi(e.target.value)}
              required
              minLength={3}
            />
          </label>
          <button
            type="submit"
            className="dugme-ana"
            disabled={profilKaydediliyor}
          >
            {profilKaydediliyor ? 'Kaydediliyor…' : 'Bilgileri Güncelle'}
          </button>
        </form>
      </section>

      <section className="kart">
        <h2>Şifre Değiştir</h2>
        <HataMesaji mesaj={sifreHata} />
        {sifreMesaj && <p className="basari-kutusu">{sifreMesaj}</p>}
        <form className="form-yigini" onSubmit={sifreFormGonder}>
          <label className="form-alani">
            <span>Mevcut Şifre</span>
            <input
              type="password"
              value={mevcutSifre}
              onChange={(e) => setMevcutSifre(e.target.value)}
              required
              autoComplete="current-password"
            />
          </label>
          <label className="form-alani">
            <span>Yeni Şifre (en az 8 karakter)</span>
            <input
              type="password"
              value={yeniSifre}
              onChange={(e) => setYeniSifre(e.target.value)}
              required
              minLength={8}
              maxLength={72}
              autoComplete="new-password"
            />
          </label>
          <label className="form-alani">
            <span>Yeni Şifre (Tekrar)</span>
            <input
              type="password"
              value={yeniSifreTekrar}
              onChange={(e) => setYeniSifreTekrar(e.target.value)}
              required
              minLength={8}
              maxLength={72}
              autoComplete="new-password"
            />
          </label>
          <button
            type="submit"
            className="dugme-ana"
            disabled={sifreKaydediliyor}
          >
            {sifreKaydediliyor ? 'Güncelleniyor…' : 'Şifreyi Güncelle'}
          </button>
        </form>
      </section>

      {kullanici.rol === 'kullanici' && (
        <section className="kart tehlike-karti">
          <h2>Kullanıcı Profilini Kalıcı Sil (E1 Uygulama Yorumu)</h2>
          <p className="bilgi">
            Bu işlem, PDF E1’deki “hesap silinince tüm verinin silinmesi”
            maddesine ilişkin <strong>uygulama yorumu</strong> olarak uygulanır:
            kullanıcı profilinizle birlikte tüm finans hesaplarınız, kişisel
            kategorileriniz, işlemleriniz, bütçeleriniz ve tekrarlayan
            kayıtlarınız 30 günlük arşiv beklenmeden anında kalıcı silinir.
            (Tekil finans hesabı veya kategori silme 30 gün arşivlenir.)
          </p>
          <HataMesaji mesaj={silmeHata} />
          <label className="form-alani">
            <span>
              Silmeyi onaylamak için kullanıcı adınızı yazın:{' '}
              <strong>{kullanici.kullaniciAdi}</strong>
            </span>
            <input
              type="text"
              value={silmeOnayMetni}
              onChange={(e) => setSilmeOnayMetni(e.target.value)}
              placeholder={kullanici.kullaniciAdi}
            />
          </label>
          <button
            type="button"
            className="dugme-tehlike"
            disabled={siliniyor}
            onClick={profilKaliciSil}
          >
            {siliniyor ? 'Siliniyor…' : 'Profilimi ve Tüm Verilerimi Kalıcı Sil'}
          </button>
        </section>
      )}
    </div>
  );
}
