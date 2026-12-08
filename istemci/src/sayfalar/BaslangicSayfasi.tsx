import { Link, Navigate } from 'react-router';
import { useOturum } from '../hooks/useOturum.ts';

export function BaslangicSayfasi() {
  const { kullanici } = useOturum();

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
      <p>
        Hesap, kategori, işlem ve aylık bütçe modülleri Aşama 3–6 kapsamında
        eklenecektir. Bu aşamada <Link to="/profil">Profil</Link> ekranından
        bilgilerinizi düzenleyebilir veya şifrenizi değiştirebilirsiniz.
      </p>
    </section>
  );
}
