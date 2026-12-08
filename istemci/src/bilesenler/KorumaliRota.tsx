import type { ReactNode } from 'react';
import { Navigate } from 'react-router';
import { useOturum } from '../hooks/useOturum.ts';
import type { Rol } from '../tipler.ts';
import { Yukleniyor } from './Yukleniyor.tsx';

interface KorumaliRotaProps {
  children: ReactNode;
  roller?: Rol[];
  ilkHesapZorunlu?: boolean;
}

/**
 * Giriş, rol yetkisi ve standart kullanıcılar için zorunlu ilk finans hesabı
 * kurulumunu denetleyen koruma bileşeni.
 */
export function KorumaliRota({
  children,
  roller,
  ilkHesapZorunlu = true,
}: KorumaliRotaProps) {
  const { kullanici, yukleniyor } = useOturum();

  if (yukleniyor) {
    return <Yukleniyor mesaj="Oturum doğrulanıyor…" />;
  }

  if (kullanici === null) {
    return <Navigate to="/giris" replace />;
  }

  if (roller && !roller.includes(kullanici.rol)) {
    return (
      <section className="kart">
        <h1>Erişim Yetkiniz Yok</h1>
        <p className="hata-kutusu" role="alert">
          Bu sayfayı görüntülemek için gerekli role sahip değilsiniz.
        </p>
      </section>
    );
  }

  if (
    ilkHesapZorunlu &&
    kullanici.rol === 'kullanici' &&
    !kullanici.ilkKurulumTamam
  ) {
    return <Navigate to="/ilk-kurulum" replace />;
  }

  return <>{children}</>;
}
