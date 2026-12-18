import assert from 'node:assert/strict';
import test from 'node:test';
import {
  ayDegistir,
  butceDurumuHesapla,
  kategoriDagiliminiHesapla,
} from '../src/yardimcilar/raporYardimcilari.ts';

test('butceDurumuHesapla %80 turuncu ve %100 kirmizi esiklerini dogru uygular', () => {
  const normal = butceDurumuHesapla(79_000, 100_000);
  assert.equal(normal.yuzde, 79);
  assert.equal(normal.seviye, 'normal');
  assert.equal(normal.genislik, 79);
  assert.equal(normal.durumMetni, null);

  const sinirda = butceDurumuHesapla(80_000, 100_000);
  assert.equal(sinirda.yuzde, 80);
  assert.equal(sinirda.seviye, 'uyari');
  assert.equal(sinirda.durumMetni, 'Sınıra Yaklaşıldı');

  const uyari99 = butceDurumuHesapla(99_999, 100_000);
  assert.equal(uyari99.yuzde, 99);
  assert.equal(uyari99.seviye, 'uyari');

  const tam100 = butceDurumuHesapla(100_000, 100_000);
  assert.equal(tam100.yuzde, 100);
  assert.equal(tam100.seviye, 'asildi');
  assert.equal(tam100.genislik, 100);
  assert.equal(tam100.durumMetni, 'Bütçe Aşıldı');

  const asildi = butceDurumuHesapla(135_000, 100_000);
  assert.equal(asildi.yuzde, 135);
  assert.equal(asildi.seviye, 'asildi');
  assert.equal(asildi.genislik, 100);
});

test('kategoriDagiliminiHesapla yalnizca gider ve kredi faizi paylarini hesaplar', () => {
  const ozet = kategoriDagiliminiHesapla([
    {
      kategoriId: 1,
      kategoriAdi: 'Maas',
      kategoriSilindiMi: false,
      kategoriArsivliMi: false,
      tur: 'gelir',
      toplamKurus: 500_000,
    },
    {
      kategoriId: 2,
      kategoriAdi: 'Kira',
      kategoriSilindiMi: false,
      kategoriArsivliMi: false,
      tur: 'gider',
      toplamKurus: 150_000,
    },
    {
      kategoriId: null,
      kategoriAdi: 'Kredi Faizi',
      kategoriSilindiMi: false,
      kategoriArsivliMi: false,
      tur: 'kredi_faizi',
      toplamKurus: 50_000,
    },
  ]);

  assert.equal(ozet.toplamGiderKurus, 200_000);
  assert.equal(ozet.kalemler.length, 2);
  assert.equal(ozet.kalemler[0].kategoriAdi, 'Kira');
  assert.equal(ozet.kalemler[0].payYuzdesi, 75);
  assert.equal(ozet.kalemler[1].kategoriAdi, 'Kredi Faizi');
  assert.equal(ozet.kalemler[1].payYuzdesi, 25);

  const bos = kategoriDagiliminiHesapla([]);
  assert.equal(bos.toplamGiderKurus, 0);
  assert.deepEqual(bos.kalemler, []);
});

test('ayDegistir yil gecislerinde tutarli calisir', () => {
  assert.equal(ayDegistir('2026-12', 1), '2027-01');
  assert.equal(ayDegistir('2027-01', -1), '2026-12');
  assert.equal(ayDegistir('2026-06', -1), '2026-05');
});
