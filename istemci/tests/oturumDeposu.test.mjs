import assert from 'node:assert/strict';
import test from 'node:test';
import {
  KULLANICI_ANAHTARI,
  TOKEN_ANAHTARI,
  oturumuKaydet,
  oturumuTemizle,
  yenilemedeOturumuYukle,
} from '../src/yardimcilar/oturumDeposu.ts';

function bellekDeposuOlustur() {
  const veri = new Map();
  return {
    getItem(anahtar) {
      return veri.has(anahtar) ? veri.get(anahtar) : null;
    },
    setItem(anahtar, deger) {
      veri.set(anahtar, deger);
    },
    removeItem(anahtar) {
      veri.delete(anahtar);
    },
  };
}

const ornekProfil = {
  id: 1,
  kullaniciAdi: 'ayse',
  ad: 'Ayse',
  soyad: 'Yilmaz',
  rol: 'kullanici',
  olusturmaZamani: '2026-12-08T10:00:00Z',
  guncellemeZamani: '2026-12-08T10:00:00Z',
  aktifHesapSayisi: 1,
  ilkKurulumTamam: true,
};

test('sayfa yenilemede gecerli token ile oturum korunur ve profil tazelenir', async () => {
  const depo = bellekDeposuOlustur();
  oturumuKaydet(depo, 'jwt-token-123', ornekProfil);

  const guncelProfil = { ...ornekProfil, ad: 'Ayse Nur', aktifHesapSayisi: 2 };
  const sonuc = await yenilemedeOturumuYukle(depo, async (token) => {
    assert.equal(token, 'jwt-token-123');
    return guncelProfil;
  });

  assert.equal(sonuc.token, 'jwt-token-123');
  assert.deepEqual(sonuc.kullanici, guncelProfil);
  assert.equal(depo.getItem(TOKEN_ANAHTARI), 'jwt-token-123');
  assert.equal(
    JSON.parse(depo.getItem(KULLANICI_ANAHTARI)).ad,
    'Ayse Nur',
  );
});

test('sayfa yenilemede 401 donerse oturum ve localStorage temizlenir', async () => {
  const depo = bellekDeposuOlustur();
  oturumuKaydet(depo, 'suresi-dolmus-token', ornekProfil);

  const sonuc = await yenilemedeOturumuYukle(depo, async () => {
    const hata = new Error('Kimlik doğrulanamadı');
    hata.status = 401;
    throw hata;
  });

  assert.equal(sonuc.token, null);
  assert.equal(sonuc.kullanici, null);
  assert.equal(depo.getItem(TOKEN_ANAHTARI), null);
  assert.equal(depo.getItem(KULLANICI_ANAHTARI), null);
});

test('cikis sonrasinda sayfa yenilemede oturum acik kalmaz', async () => {
  const depo = bellekDeposuOlustur();
  oturumuKaydet(depo, 'jwt-token-123', ornekProfil);
  oturumuTemizle(depo);

  let sunucuCagrildi = false;
  const sonuc = await yenilemedeOturumuYukle(depo, async () => {
    sunucuCagrildi = true;
    return ornekProfil;
  });

  assert.equal(sunucuCagrildi, false);
  assert.equal(sonuc.token, null);
  assert.equal(sonuc.kullanici, null);
});
