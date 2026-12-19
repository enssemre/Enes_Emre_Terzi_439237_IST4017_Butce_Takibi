import { BrowserRouter, Route, Routes } from 'react-router';
import { Duzen } from './bilesenler/Duzen.tsx';
import { KorumaliRota } from './bilesenler/KorumaliRota.tsx';
import { OturumProvider } from './context/OturumContext.tsx';
import { BaslangicSayfasi } from './sayfalar/BaslangicSayfasi.tsx';
import { BulunamadiSayfasi } from './sayfalar/BulunamadiSayfasi.tsx';
import { ButcelerSayfasi } from './sayfalar/ButcelerSayfasi.tsx';
import { CsvAktarimSayfasi } from './sayfalar/CsvAktarimSayfasi.tsx';
import { GirisSayfasi } from './sayfalar/GirisSayfasi.tsx';
import { HesaplarSayfasi } from './sayfalar/HesaplarSayfasi.tsx';
import { IlkKurulumSayfasi } from './sayfalar/IlkKurulumSayfasi.tsx';
import { IslemFormuSayfasi } from './sayfalar/IslemFormuSayfasi.tsx';
import { IslemlerSayfasi } from './sayfalar/IslemlerSayfasi.tsx';
import { KategorilerSayfasi } from './sayfalar/KategorilerSayfasi.tsx';
import { KrediKartlariSayfasi } from './sayfalar/KrediKartlariSayfasi.tsx';
import { KayitSayfasi } from './sayfalar/KayitSayfasi.tsx';
import { ProfilSayfasi } from './sayfalar/ProfilSayfasi.tsx';
import { TekrarlayanIslemlerSayfasi } from './sayfalar/TekrarlayanIslemlerSayfasi.tsx';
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
              path="kredi-kartlari"
              element={
                <KorumaliRota roller={['kullanici']}>
                  <KrediKartlariSayfasi />
                </KorumaliRota>
              }
            />
            <Route
              path="kategoriler"
              element={
                <KorumaliRota roller={['kullanici']}>
                  <KategorilerSayfasi />
                </KorumaliRota>
              }
            />
            <Route
              path="butceler"
              element={
                <KorumaliRota roller={['kullanici']}>
                  <ButcelerSayfasi />
                </KorumaliRota>
              }
            />
            <Route
              path="islemler"
              element={
                <KorumaliRota roller={['kullanici']}>
                  <IslemlerSayfasi />
                </KorumaliRota>
              }
            />
            <Route
              path="islemler/csv"
              element={
                <KorumaliRota roller={['kullanici']}>
                  <CsvAktarimSayfasi />
                </KorumaliRota>
              }
            />
            <Route
              path="tekrarlayan-islemler"
              element={
                <KorumaliRota roller={['kullanici']}>
                  <TekrarlayanIslemlerSayfasi />
                </KorumaliRota>
              }
            />
            <Route
              path="islemler/yeni"
              element={
                <KorumaliRota roller={['kullanici']}>
                  <IslemFormuSayfasi />
                </KorumaliRota>
              }
            />
            <Route
              path="islemler/:id"
              element={
                <KorumaliRota roller={['kullanici']}>
                  <IslemFormuSayfasi />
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
