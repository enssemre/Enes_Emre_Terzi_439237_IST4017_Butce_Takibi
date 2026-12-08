import { useState, type FormEvent } from 'react';
import { Link, Navigate, useNavigate } from 'react-router';
import { ApiHatasi } from '../api/istemci.ts';
import { HataMesaji } from '../bilesenler/HataMesaji.tsx';
import { useOturum } from '../hooks/useOturum.ts';

export function GirisSayfasi() {
  const { kullanici, girisYap } = useOturum();
  const yonlendir = useNavigate();

  const [kullaniciAdi, setKullaniciAdi] = useState('');
  const [sifre, setSifre] = useState('');
  const [gonderiliyor, setGonderiliyor] = useState(false);
  const [hata, setHata] = useState<string | null>(null);

  if (kullanici !== null) {
    if (kullanici.rol === 'yonetici') {
      return <Navigate to="/yonetim" replace />;
    }
    return (
      <Navigate
        to={kullanici.ilkKurulumTamam ? '/' : '/ilk-kurulum'}
        replace
      />
    );
  }

  async function formGonder(e: FormEvent) {
    e.preventDefault();
    setHata(null);
    setGonderiliyor(true);
    try {
      const profil = await girisYap(kullaniciAdi.trim(), sifre);
      if (profil.rol === 'yonetici') {
        yonlendir('/yonetim');
      } else if (!profil.ilkKurulumTamam) {
        yonlendir('/ilk-kurulum');
      } else {
        yonlendir('/');
      }
    } catch (err: unknown) {
      if (err instanceof ApiHatasi) {
        setHata(err.message);
      } else {
        setHata('Giriş sırasında beklenmeyen bir hata oluştu.');
      }
    } finally {
      setGonderiliyor(false);
    }
  }

  return (
    <section className="kart dar-kart">
      <h1>Giriş Yap</h1>
      <HataMesaji mesaj={hata} />
      <form className="form-yigini" onSubmit={formGonder}>
        <label className="form-alani">
          <span>Kullanıcı Adı</span>
          <input
            type="text"
            value={kullaniciAdi}
            onChange={(e) => setKullaniciAdi(e.target.value)}
            required
            autoComplete="username"
          />
        </label>
        <label className="form-alani">
          <span>Şifre</span>
          <input
            type="password"
            value={sifre}
            onChange={(e) => setSifre(e.target.value)}
            required
            autoComplete="current-password"
          />
        </label>
        <button type="submit" className="dugme-ana" disabled={gonderiliyor}>
          {gonderiliyor ? 'Giriş yapılıyor…' : 'Giriş Yap'}
        </button>
      </form>
      <p className="alt-not">
        Hesabınız yok mu? <Link to="/kayit">Kayıt olun ve ilk hesabınızı kurun</Link>
      </p>
    </section>
  );
}
