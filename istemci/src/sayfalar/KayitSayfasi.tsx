import { useState, type FormEvent } from 'react';
import { Link, Navigate, useNavigate } from 'react-router';
import { ApiHatasi } from '../api/istemci.ts';
import { HataMesaji } from '../bilesenler/HataMesaji.tsx';
import { useOturum } from '../hooks/useOturum.ts';
import type { HesapTuru } from '../tipler.ts';
import { kurusaCevir } from '../yardimcilar/paraFormat.ts';

function utf8BaytUzunlugu(metin: string): number {
  return new TextEncoder().encode(metin).length;
}

function sifirVeyaPozitifKurusaCevir(metin: string): number | null {
  const temiz = metin.trim();
  if (temiz === '' || temiz === '0' || temiz === '0,0' || temiz === '0,00') {
    return 0;
  }
  return kurusaCevir(temiz);
}

export function KayitSayfasi() {
  const { kullanici, kayitOl } = useOturum();
  const yonlendir = useNavigate();

  const [ad, setAd] = useState('');
  const [soyad, setSoyad] = useState('');
  const [kullaniciAdi, setKullaniciAdi] = useState('');
  const [sifre, setSifre] = useState('');

  const [hesapAdi, setHesapAdi] = useState('');
  const [hesapTuru, setHesapTuru] = useState<HesapTuru>('nakit');
  const [acilisTutari, setAcilisTutari] = useState('0,00');
  const [krediLimiti, setKrediLimiti] = useState('');

  const [gonderiliyor, setGonderiliyor] = useState(false);
  const [hata, setHata] = useState<string | null>(null);

  if (kullanici !== null) {
    return <Navigate to={kullanici.rol === 'yonetici' ? '/yonetim' : '/'} replace />;
  }

  async function formGonder(e: FormEvent) {
    e.preventDefault();
    if (gonderiliyor) return;
    setHata(null);

    if (sifre.length < 8) {
      setHata('Şifre en az 8 karakter olmalıdır.');
      return;
    }
    if (sifre.length > 72 || utf8BaytUzunlugu(sifre) > 72) {
      setHata('Şifre en fazla 72 karakter ve 72 UTF-8 bayt olabilir.');
      return;
    }

    const acilisKurus = sifirVeyaPozitifKurusaCevir(acilisTutari);
    if (acilisKurus === null) {
      setHata('Açılış bakiyesi geçerli bir Türkçe tutar olmalıdır (ör. 1250,50).');
      return;
    }

    let krediLimitiKurus: number | null = null;
    if (hesapTuru === 'kredi' && krediLimiti.trim() !== '') {
      krediLimitiKurus = kurusaCevir(krediLimiti);
      if (krediLimitiKurus === null) {
        setHata('Kredi limiti pozitif geçerli bir tutar olmalıdır (ör. 15000,00).');
        return;
      }
    }

    setGonderiliyor(true);
    try {
      await kayitOl({
        ad: ad.trim(),
        soyad: soyad.trim(),
        kullaniciAdi: kullaniciAdi.trim(),
        sifre,
        ilkHesap: {
          ad: hesapAdi.trim(),
          tur: hesapTuru,
          acilisKurus,
          krediLimitiKurus,
        },
      });
      yonlendir('/');
    } catch (err: unknown) {
      if (err instanceof ApiHatasi) {
        setHata(err.message);
      } else {
        setHata('Kayıt sırasında beklenmeyen bir hata oluştu.');
      }
    } finally {
      setGonderiliyor(false);
    }
  }

  return (
    <section className="kart orta-kart">
      <h1>Kayıt Ol ve İlk Finans Hesabını Kur</h1>
      <p className="bilgi">
        Kayıtta e-posta adresi istenmez. Devam etmek için ilk finans hesabınızı
        oluşturmanız gerekir.
      </p>
      <HataMesaji mesaj={hata} />
      <form className="form-yigini" onSubmit={formGonder}>
        <fieldset className="form-grubu">
          <legend>Kişisel Bilgiler</legend>
          <label className="form-alani">
            <span>Ad</span>
            <input
              type="text"
              value={ad}
              onChange={(e) => setAd(e.target.value)}
              required
              maxLength={80}
            />
          </label>
          <label className="form-alani">
            <span>Soyad</span>
            <input
              type="text"
              value={soyad}
              onChange={(e) => setSoyad(e.target.value)}
              required
              maxLength={80}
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
              maxLength={50}
              autoComplete="username"
            />
          </label>
          <label className="form-alani">
            <span>Şifre (en az 8 karakter, en fazla 72 UTF-8 bayt)</span>
            <input
              type="password"
              value={sifre}
              onChange={(e) => setSifre(e.target.value)}
              required
              minLength={8}
              maxLength={72}
              autoComplete="new-password"
            />
          </label>
        </fieldset>

        <fieldset className="form-grubu">
          <legend>İlk Finans Hesabı (Zorunlu)</legend>
          <label className="form-alani">
            <span>Hesap Adı</span>
            <input
              type="text"
              value={hesapAdi}
              onChange={(e) => setHesapAdi(e.target.value)}
              placeholder="Ör. Cüzdan veya Vadesiz Hesap"
              required
              maxLength={100}
            />
          </label>
          <label className="form-alani">
            <span>Hesap Türü</span>
            <select
              value={hesapTuru}
              onChange={(e) => setHesapTuru(e.target.value as HesapTuru)}
            >
              <option value="nakit">Nakit</option>
              <option value="banka">Banka</option>
              <option value="kredi">Kredi Kartı</option>
            </select>
          </label>
          <label className="form-alani">
            <span>
              {hesapTuru === 'kredi'
                ? 'Açılış Ekstre Borcu (TL, ör. 0,00)'
                : 'Açılış Bakiyesi (TL, ör. 1500,00)'}
            </span>
            <input
              type="text"
              value={acilisTutari}
              onChange={(e) => setAcilisTutari(e.target.value)}
              required
            />
          </label>
          {hesapTuru === 'kredi' && (
            <label className="form-alani">
              <span>Kredi Limiti (TL, isteğe bağlı)</span>
              <input
                type="text"
                value={krediLimiti}
                onChange={(e) => setKrediLimiti(e.target.value)}
                placeholder="Ör. 20000,00"
              />
            </label>
          )}
        </fieldset>

        <button type="submit" className="dugme-ana" disabled={gonderiliyor}>
          {gonderiliyor ? 'Hesap oluşturuluyor…' : 'Kaydı Tamamla'}
        </button>
      </form>
      <p className="alt-not">
        Zaten hesabınız var mı? <Link to="/giris">Giriş yapın</Link>
      </p>
    </section>
  );
}
