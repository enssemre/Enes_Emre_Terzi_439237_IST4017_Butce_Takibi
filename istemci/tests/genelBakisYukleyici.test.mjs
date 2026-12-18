import assert from 'node:assert/strict';
import test from 'node:test';
import { genelBakisYukleyiciOlustur } from '../src/yardimcilar/genelBakisYukleyici.ts';

function sahteGenelBakis(ay) {
  return {
    ay,
    aylikRapor: {
      ay,
      toplamGelirKurus: 100000,
      toplamGiderKurus: 40000,
      netKurus: 60000,
      kategoriKalemleri: [],
      krediFaiziKurus: 0,
    },
    hesapOzeti: {
      nakitBankaToplamiKurus: 50000,
      eksiBakiyeBorcToplamiKurus: 0,
      krediBorcToplamiKurus: 0,
      netBakiyeKurus: 50000,
    },
    hesaplar: [],
    butceler: [],
    sonIslemler: [],
  };
}

function ertelenmis() {
  let coz;
  let reddet;
  const soz = new Promise((resolve, reject) => {
    coz = resolve;
    reddet = reject;
  });
  return { soz, coz, reddet };
}

test('ay degistirildiginde onceki ay verisi temizlenir ve yeni ay yuklenir', async () => {
  const durumlar = [];
  const yukleyici = genelBakisYukleyiciOlustur(
    async (ay) => sahteGenelBakis(ay),
    (durum) => durumlar.push(durum),
  );

  await yukleyici.yukle('2026-12');
  await yukleyici.yukle('2026-11');

  assert.equal(durumlar.length, 4);
  assert.deepEqual(
    durumlar.map((d) => ({
      ay: d.ay,
      yukleniyor: d.yukleniyor,
      veriAyi: d.veri ? d.veri.ay : null,
      hata: d.hata,
    })),
    [
      { ay: '2026-12', yukleniyor: true, veriAyi: null, hata: null },
      { ay: '2026-12', yukleniyor: false, veriAyi: '2026-12', hata: null },
      { ay: '2026-11', yukleniyor: true, veriAyi: null, hata: null },
      { ay: '2026-11', yukleniyor: false, veriAyi: '2026-11', hata: null },
    ],
  );
});

test('yeni ay hatasi onceki veriyi gizler ve tekrar deneme basarili olur', async () => {
  const durumlar = [];
  let hataVer = true;
  const yukleyici = genelBakisYukleyiciOlustur(
    async (ay) => {
      if (ay === '2026-11' && hataVer) {
        throw new Error('Sunucu hatası');
      }
      return sahteGenelBakis(ay);
    },
    (durum) => durumlar.push(durum),
  );

  await yukleyici.yukle('2026-12');
  await yukleyici.yukle('2026-11');

  const hataDurumu = durumlar[durumlar.length - 1];
  assert.equal(hataDurumu.ay, '2026-11');
  assert.equal(hataDurumu.yukleniyor, false);
  assert.equal(hataDurumu.veri, null);
  assert.equal(hataDurumu.hata, 'Sunucu hatası');

  hataVer = false;
  await yukleyici.yukle('2026-11');

  const sonDurum = durumlar[durumlar.length - 1];
  assert.equal(sonDurum.ay, '2026-11');
  assert.equal(sonDurum.yukleniyor, false);
  assert.equal(sonDurum.hata, null);
  assert.equal(sonDurum.veri?.ay, '2026-11');
});

test('hizli ay degisiminde iptal edilen eski istekler yeni istegin durumunu bozmaz', async () => {
  const durumlar = [];
  const bekleyenler = new Map();

  const yukleyici = genelBakisYukleyiciOlustur(
    (ay, signal) => {
      const kayit = ertelenmis();
      signal.addEventListener(
        'abort',
        () => kayit.reddet(new DOMException('İptal edildi', 'AbortError')),
        { once: true },
      );
      bekleyenler.set(ay, { kayit, signal });
      return kayit.soz;
    },
    (durum) => durumlar.push(durum),
  );

  const p1 = yukleyici.yukle('2026-12');
  const p2 = yukleyici.yukle('2026-11');
  const p3 = yukleyici.yukle('2026-10');

  // Eski isteklerin iptal edildigini dogrula ve mikro gorevlerin akmasini bekle
  assert.equal(bekleyenler.get('2026-12').signal.aborted, true);
  assert.equal(bekleyenler.get('2026-11').signal.aborted, true);
  assert.equal(bekleyenler.get('2026-10').signal.aborted, false);

  await p1;
  await p2;

  // Eski isteklerin AbortError ile sonlanmasi yukleniyor durumunu false yapmamali
  const sonAraDurum = durumlar[durumlar.length - 1];
  assert.equal(sonAraDurum.ay, '2026-10');
  assert.equal(sonAraDurum.yukleniyor, true);
  assert.equal(sonAraDurum.veri, null);
  assert.equal(sonAraDurum.hata, null);

  bekleyenler.get('2026-10').kayit.coz(sahteGenelBakis('2026-10'));
  await p3;

  const finalDurum = durumlar[durumlar.length - 1];
  assert.equal(finalDurum.ay, '2026-10');
  assert.equal(finalDurum.yukleniyor, false);
  assert.equal(finalDurum.hata, null);
  assert.equal(finalDurum.veri?.ay, '2026-10');
});

test('sinyal iptalini yoksayip gec donen eski istek yeni ayi ezemez', async () => {
  const durumlar = [];
  const bekleyenler = new Map();

  const yukleyici = genelBakisYukleyiciOlustur(
    (ay) => {
      const kayit = ertelenmis();
      bekleyenler.set(ay, kayit);
      return kayit.soz;
    },
    (durum) => durumlar.push(durum),
  );

  const p1 = yukleyici.yukle('2026-12');
  const p2 = yukleyici.yukle('2026-11');

  bekleyenler.get('2026-11').coz(sahteGenelBakis('2026-11'));
  await p2;

  // Eski istek yeni istekten sonra hem cozulmeyi hem reddedilmeyi denese bile yoksayilmali
  bekleyenler.get('2026-12').coz(sahteGenelBakis('2026-12'));
  await p1;

  const p3 = yukleyici.yukle('2026-10');
  const durumSayisiOnce = durumlar.length;
  bekleyenler.get('2026-10').coz(sahteGenelBakis('2026-10'));
  await p3;

  const sonDurum = durumlar[durumlar.length - 1];
  assert.equal(sonDurum.ay, '2026-10');
  assert.equal(sonDurum.veri?.ay, '2026-10');
  assert.ok(durumlar.length >= durumSayisiOnce);
  assert.ok(
    !durumlar.some((d) => d.ay === '2026-12' && d.veri?.ay === '2026-12'),
  );
});
