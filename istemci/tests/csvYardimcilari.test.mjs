import assert from 'node:assert/strict';
import test from 'node:test';
import {
  csvAyiriciTahminEt,
  csvBasliklariOku,
  csvSatirAyristir,
  secilebilirSatirNolari,
  varsayilanSutunEslestirmeOner,
} from '../src/yardimcilar/csvYardimcilari.ts';

test('csvAyiriciTahminEt noktali virgul, virgul ve sekmeyi dogru tespit eder', () => {
  assert.equal(csvAyiriciTahminEt('Tarih;Tutar;Aciklama\n01.12.2026;-50,00;Test'), ';');
  assert.equal(csvAyiriciTahminEt('Date,Amount,Description\n2026-12-01,-50.00,Test'), ',');
  assert.equal(csvAyiriciTahminEt('Tarih\tTutar\tAciklama\n01.12.2026\t-50,00\tTest'), '\t');
});

test('csvSatirAyristir tirnak icindeki ayiricilari korur', () => {
  const hucreler = csvSatirAyristir(
    '"01.12.2026","-1.250,50","Market, ""A"" subesi"',
    ',',
  );
  assert.deepEqual(hucreler, ['01.12.2026', '-1.250,50', 'Market, "A" subesi']);
});

test('csvBasliklariOku BOM karakterini temizler ve otomatik sutun eslestirir', () => {
  const { ayirici, basliklar } = csvBasliklariOku(
    '\uFEFFİşlem Tarihi;Tutar (TL);Açıklama;İşlem Türü;Kategori\n',
  );
  assert.equal(ayirici, ';');
  assert.deepEqual(basliklar, [
    'İşlem Tarihi',
    'Tutar (TL)',
    'Açıklama',
    'İşlem Türü',
    'Kategori',
  ]);

  const oneri = varsayilanSutunEslestirmeOner(basliklar);
  assert.equal(oneri.tarihSutunu, 'İşlem Tarihi');
  assert.equal(oneri.tutarSutunu, 'Tutar (TL)');
  assert.equal(oneri.aciklamaSutunu, 'Açıklama');
  assert.equal(oneri.turSutunu, 'İşlem Türü');
  assert.equal(oneri.kategoriSutunu, 'Kategori');
});

test('secilebilirSatirNolari yalnizca aktarilabilir satirlari dondurur', () => {
  const secilebilirler = secilebilirSatirNolari([
    {
      satirNo: 1,
      durum: 'aktarilabilir',
      secilebilirMi: true,
      nedenler: [],
      tarih: '2026-12-01',
      tur: 'gider',
      tutarKurus: 1000,
      aciklama: 'Gecerli',
      kategoriId: 1,
      kategoriAdi: 'Market',
      eslesenIslemId: null,
      hamTarih: '01.12.2026',
      hamTutar: '-10,00',
      hamTur: '',
      hamKategori: '',
    },
    {
      satirNo: 2,
      durum: 'supheli_tekrar',
      secilebilirMi: false,
      nedenler: ['Tekrar'],
      tarih: '2026-12-01',
      tur: 'gider',
      tutarKurus: 1000,
      aciklama: 'Tekrar',
      kategoriId: 1,
      kategoriAdi: 'Market',
      eslesenIslemId: 9,
      hamTarih: '01.12.2026',
      hamTutar: '-10,00',
      hamTur: '',
      hamKategori: '',
    },
    {
      satirNo: 3,
      durum: 'hatali',
      secilebilirMi: false,
      nedenler: ['Hatali tutar'],
      tarih: '2026-12-02',
      tur: null,
      tutarKurus: null,
      aciklama: 'Bozuk',
      kategoriId: null,
      kategoriAdi: null,
      eslesenIslemId: null,
      hamTarih: '02.12.2026',
      hamTutar: 'abc',
      hamTur: '',
      hamKategori: '',
    },
  ]);

  assert.deepEqual(secilebilirler, [1]);
});
