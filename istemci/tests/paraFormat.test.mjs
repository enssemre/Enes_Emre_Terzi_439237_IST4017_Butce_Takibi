import assert from 'node:assert/strict';
import test from 'node:test';
import {
  kurusaCevir,
  kurusuGirdiMetnineCevir,
  tlBicimle,
} from '../src/yardimcilar/paraFormat.ts';

test('gecerli Turkce ondalik tutarlari dogru kurusa cevirir', () => {
  assert.equal(kurusaCevir('12,50'), 1250);
  assert.equal(kurusaCevir('12,5'), 1250);
  assert.equal(kurusaCevir('100'), 10000);
  assert.equal(kurusaCevir('0,01'), 1);
  assert.equal(kurusaCevir(' 45,09 '), 4509);
});

test('hatali, sifir, negatif veya tasan tutar girislerini reddeder', () => {
  assert.equal(kurusaCevir('0'), null);
  assert.equal(kurusaCevir('0,00'), null);
  assert.equal(kurusaCevir('-12,50'), null);
  assert.equal(kurusaCevir('12.50'), null);
  assert.equal(kurusaCevir('1.200,50'), null);
  assert.equal(kurusaCevir('12,555'), null);
  assert.equal(kurusaCevir('abc'), null);
  assert.equal(kurusaCevir('99999999999999999999,00'), null);
  assert.equal(kurusaCevir('10000000001,00'), null);
});

test('tlBicimle ve kurusuGirdiMetnineCevir tutarli bicim üretir', () => {
  assert.equal(tlBicimle(1250), '12,50 TL');
  assert.equal(tlBicimle(-12550), '-125,50 TL');
  assert.equal(kurusuGirdiMetnineCevir(1250), '12,50');
});
