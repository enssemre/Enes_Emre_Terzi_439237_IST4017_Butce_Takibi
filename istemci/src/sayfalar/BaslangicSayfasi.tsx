import { useEffect, useState } from 'react';
import { Link, Navigate } from 'react-router';
import { hesapOzetiniGetir } from '../api/hesaplar.ts';
import { useOturum } from '../hooks/useOturum.ts';
import type { HesapOzeti } from '../tipler.ts';
import { tlBicimle } from '../yardimcilar/paraFormat.ts';

export function BaslangicSayfasi() {
  const { kullanici, token } = useOturum();
  const [ozet, setOzet] = useState<HesapOzeti | null>(null);

  useEffect(() => {
    if (!token || kullanici?.rol !== 'kullanici') return;
    const denetleyici = new AbortController();
    hesapOzetiniGetir(token, denetleyici.signal)
      .then(setOzet)
      .catch(() => {});
    return () => denetleyici.abort();
  }, [kullanici?.rol, token]);

  if (kullanici?.rol === 'yonetici') {
    return <Navigate to="/yonetim" replace />;
  }

  return (
    <section className="kart">
      <h1>
        Hoş geldiniz, {kullanici?.ad} {kullanici?.soyad}
      </h1>
      <p className="bilgi">
        Oturumunuz aktif ve sayfa yenilendiğinde sunucu doğrulamasıyla korunur.
        Aktif finans hesabı sayınız: <strong>{kullanici?.aktifHesapSayisi ?? 0}</strong>.
      </p>
      {ozet && (
        <dl className="durum-listesi">
          <div>
            <dt>Nakit / Banka Toplamı</dt>
            <dd>{tlBicimle(ozet.nakitBankaToplamKurus)}</dd>
          </div>
          <div>
            <dt>Kredi Kartı Borcu</dt>
            <dd className={ozet.krediBorcuKurus > 0 ? 'metin-tehlike' : ''}>
              {tlBicimle(ozet.krediBorcuKurus)}
            </dd>
          </div>
          <div>
            <dt>Net Bakiye</dt>
            <dd className={ozet.netBakiyeKurus < 0 ? 'metin-tehlike' : ''}>
              {tlBicimle(ozet.netBakiyeKurus)}
            </dd>
          </div>
        </dl>
      )}
      <div className="eylem-grubu" style={{ marginTop: '1rem' }}>
        <Link to="/hesaplar" className="baglanti-dugme">
          Finans Hesaplarını Yönet
        </Link>
        <Link to="/profil" className="baglanti-dugme">
          Profil Ayarları
        </Link>
      </div>
    </section>
  );
}
