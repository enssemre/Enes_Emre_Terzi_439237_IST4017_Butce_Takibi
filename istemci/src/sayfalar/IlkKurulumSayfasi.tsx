import { useState, type FormEvent } from 'react';
import { Link, Navigate, useNavigate } from 'react-router';
import { ApiHatasi } from '../api/istemci.ts';
import { ilkHesapOlustur } from '../api/profil.ts';
import { HataMesaji } from '../bilesenler/HataMesaji.tsx';
import { useOturum } from '../hooks/useOturum.ts';
import type { HesapTuru } from '../tipler.ts';
import { kurusaCevir } from '../yardimcilar/paraFormat.ts';

function sifirVeyaPozitifKurusaCevir(metin: string): number | null {
  const temiz = metin.trim();
  if (temiz === '' || temiz === '0' || temiz === '0,0' || temiz === '0,00') {
    return 0;
  }
  return kurusaCevir(temiz);
}

export function IlkKurulumSayfasi() {
  const { kullanici, token, profiliYenile } = useOturum();
  const yonlendir = useNavigate();

  const [ad, setAd] = useState('');
  const [tur, setTur] = useState<HesapTuru>('nakit');
  const [acilisTutari, setAcilisTutari] = useState('0,00');
  const [krediLimiti, setKrediLimiti] = useState('');
  const [gonderiliyor, setGonderiliyor] = useState(false);
  const [hata, setHata] = useState<string | null>(null);

  if (kullanici === null || token === null) {
    return <Navigate to="/giris" replace />;
  }
  if (kullanici.rol === 'yonetici') {
    return <Navigate to="/yonetim" replace />;
  }
  if (kullanici.ilkKurulumTamam) {
    return <Navigate to="/" replace />;
  }

  async function formGonder(e: FormEvent) {
    e.preventDefault();
    setHata(null);
    const acilisKurus = sifirVeyaPozitifKurusaCevir(acilisTutari);
    if (acilisKurus === null) {
      setHata('Geçerli bir açılış tutarı girin (ör. 1000,00).');
      return;
    }

    let krediLimitiKurus: number | null = null;
    if (tur === 'kredi' && krediLimiti.trim() !== '') {
      krediLimitiKurus = kurusaCevir(krediLimiti);
      if (krediLimitiKurus === null) {
        setHata('Kredi limiti geçerli pozitif bir tutar olmalıdır.');
        return;
      }
    }

    setGonderiliyor(true);
    try {
      await ilkHesapOlustur(
        {
          ad: ad.trim(),
          tur,
          acilisKurus,
          krediLimitiKurus,
        },
        token!,
      );
      await profiliYenile();
      yonlendir('/');
    } catch (err: unknown) {
      if (err instanceof ApiHatasi) {
        setHata(err.message);
      } else {
        setHata('İlk hesap oluşturulamadı.');
      }
    } finally {
      setGonderiliyor(false);
    }
  }

  return (
    <section className="kart dar-kart">
      <h1>İlk Finans Hesabınızı Oluşturun</h1>
      <p className="bilgi">
        Uygulamayı kullanmaya başlamak için en az bir finans hesabı (nakit, banka
        veya kredi) tanımlamalısınız. Bu adım atlanamaz.
      </p>
      <HataMesaji mesaj={hata} />
      <form className="form-yigini" onSubmit={formGonder}>
        <label className="form-alani">
          <span>Hesap Adı</span>
          <input
            type="text"
            value={ad}
            onChange={(e) => setAd(e.target.value)}
            required
            maxLength={100}
          />
        </label>
        <label className="form-alani">
          <span>Hesap Türü</span>
          <select
            value={tur}
            onChange={(e) => setTur(e.target.value as HesapTuru)}
          >
            <option value="nakit">Nakit</option>
            <option value="banka">Banka</option>
            <option value="kredi">Kredi Kartı</option>
          </select>
        </label>
        <label className="form-alani">
          <span>Açılış Tutarı (TL)</span>
          <input
            type="text"
            value={acilisTutari}
            onChange={(e) => setAcilisTutari(e.target.value)}
            required
          />
        </label>
        {tur === 'kredi' && (
          <label className="form-alani">
            <span>Kredi Limiti (TL, isteğe bağlı)</span>
            <input
              type="text"
              value={krediLimiti}
              onChange={(e) => setKrediLimiti(e.target.value)}
            />
          </label>
        )}
        <button type="submit" className="dugme-ana" disabled={gonderiliyor}>
          {gonderiliyor ? 'Kaydediliyor…' : 'Hesabı Oluştur ve Devam Et'}
        </button>
      </form>
      <p className="alt-not">
        Arşivlenmiş bir hesabınız varsa{' '}
        <Link to="/hesaplar">Hesaplar ekranından geri yükleyebilirsiniz</Link>.
      </p>
    </section>
  );
}
