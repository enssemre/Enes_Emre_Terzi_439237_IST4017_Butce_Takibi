import { BrowserRouter, Route, Routes } from 'react-router';
import { Duzen } from './bilesenler/Duzen.tsx';
import { KorumaliRota } from './bilesenler/KorumaliRota.tsx';
import { OturumProvider } from './context/OturumContext.tsx';
import { BaslangicSayfasi } from './sayfalar/BaslangicSayfasi.tsx';
import { BulunamadiSayfasi } from './sayfalar/BulunamadiSayfasi.tsx';
import { GirisSayfasi } from './sayfalar/GirisSayfasi.tsx';
import { HesaplarSayfasi } from './sayfalar/HesaplarSayfasi.tsx';
import { IlkKurulumSayfasi } from './sayfalar/IlkKurulumSayfasi.tsx';
import { KayitSayfasi } from './sayfalar/KayitSayfasi.tsx';
import { ProfilSayfasi } from './sayfalar/ProfilSayfasi.tsx';
import { YonetimPaneli } from './sayfalar/YonetimPaneli.tsx';

export function App() {
  return (
    <BrowserRouter>
      <OturumProvider>
        <Routes>
          <Route element={<Duzen />}>
            <Route path="giris" element={<GirisSayfasi />} />
            <Route path="kayit" element={<KayitSayfasi />} />
            <Route
              path="ilk-kurulum"
              element={
                <KorumaliRota
                  roller={['kullanici']}
                  ilkHesapZorunlu={false}
                >
                  <IlkKurulumSayfasi />
                </KorumaliRota>
              }
            />
            <Route
              index
              element={
                <KorumaliRota>
                  <BaslangicSayfasi />
                </KorumaliRota>
              }
            />
            <Route
              path="hesaplar"
              element={
                <KorumaliRota
                  roller={['kullanici']}
                  ilkHesapZorunlu={false}
                >
                  <HesaplarSayfasi />
                </KorumaliRota>
              }
            />
            <Route
              path="profil"
              element={
                <KorumaliRota ilkHesapZorunlu={false}>
                  <ProfilSayfasi />
                </KorumaliRota>
              }
            />
            <Route
              path="yonetim"
              element={
                <KorumaliRota roller={['yonetici']} ilkHesapZorunlu={false}>
                  <YonetimPaneli />
                </KorumaliRota>
              }
            />
            <Route path="*" element={<BulunamadiSayfasi />} />
          </Route>
        </Routes>
      </OturumProvider>
    </BrowserRouter>
  );
}
