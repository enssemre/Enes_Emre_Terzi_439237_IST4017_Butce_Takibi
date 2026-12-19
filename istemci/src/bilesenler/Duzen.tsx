import { Link, Outlet, useLocation, useNavigate } from 'react-router';
import { useOturum } from '../hooks/useOturum.ts';

export function Duzen() {
  const { kullanici, cikisYap } = useOturum();
  const yonlendir = useNavigate();
  const konum = useLocation();

  function cikisIslem() {
    cikisYap();
    yonlendir('/giris');
  }

  return (
    <div className="uygulama-kapsayici">
      <header className="ust-cubuk">
        <div className="ust-cubuk-icerik">
          <Link
            to={kullanici?.rol === 'yonetici' ? '/yonetim' : '/'}
            className="marka"
          >
            Kişisel Bütçe Takibi
          </Link>
          <nav className="ana-menu" aria-label="Ana gezinme">
            {kullanici === null && (
              <>
                <Link to="/giris">Giriş</Link>
                <Link to="/kayit">Kayıt Ol</Link>
              </>
            )}
            {kullanici?.rol === 'kullanici' && (
              <>
                <Link to="/">Genel Bakış</Link>
                <Link to="/islemler">İşlemler</Link>
                <Link to="/tekrarlayan-islemler">Tekrarlayanlar</Link>
                <Link to="/hesaplar">Hesaplar</Link>
                <Link to="/kredi-kartlari">Kredi Kartları</Link>
                <Link to="/kategoriler">Kategoriler</Link>
                <Link to="/butceler">Bütçeler</Link>
                <Link to="/profil">Profil</Link>
                <button
                  type="button"
                  className="dugme-ikincil"
                  onClick={cikisIslem}
                >
                  Çıkış ({kullanici.kullaniciAdi})
                </button>
              </>
            )}
            {kullanici?.rol === 'yonetici' && (
              <>
                <Link to="/yonetim">Yönetim Paneli</Link>
                <Link to="/profil">Profil</Link>
                <button
                  type="button"
                  className="dugme-ikincil"
                  onClick={cikisIslem}
                >
                  Çıkış ({kullanici.kullaniciAdi})
                </button>
              </>
            )}
          </nav>
        </div>
      </header>
      <main className="ana-icerik">
        <Outlet />
      </main>
      {kullanici?.rol === 'kullanici' && (
        <nav className="mobil-alt-menu" aria-label="Mobil alt gezinme">
          <Link to="/" className={konum.pathname === '/' ? 'aktif' : ''}>
            Özet
          </Link>
          <Link
            to="/islemler"
            className={konum.pathname.startsWith('/islemler') ? 'aktif' : ''}
          >
            İşlemler
          </Link>
          <Link
            to="/hesaplar"
            className={konum.pathname.startsWith('/hesaplar') ? 'aktif' : ''}
          >
            Hesaplar
          </Link>
          <Link
            to="/kredi-kartlari"
            className={
              konum.pathname.startsWith('/kredi-kartlari') ? 'aktif' : ''
            }
          >
            Kartlar
          </Link>
          <Link
            to="/butceler"
            className={konum.pathname.startsWith('/butceler') ? 'aktif' : ''}
          >
            Bütçeler
          </Link>
        </nav>
      )}
    </div>
  );
}
