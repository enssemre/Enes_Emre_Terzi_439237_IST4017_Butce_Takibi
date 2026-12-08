import { Link } from 'react-router';

export function BulunamadiSayfasi() {
  return (
    <section className="kart">
      <h1>Sayfa Bulunamadı</h1>
      <p>Aradığınız sayfa henüz mevcut değil veya taşındı.</p>
      <Link to="/" className="baglanti-dugme">
        Başlangıca Dön
      </Link>
    </section>
  );
}
