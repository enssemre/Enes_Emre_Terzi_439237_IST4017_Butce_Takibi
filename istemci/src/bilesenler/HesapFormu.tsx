import { useEffect, useState, type FormEvent } from 'react';
import type { Hesap, HesapTuru } from '../tipler.ts';
import { kurusaCevir } from '../yardimcilar/paraFormat.ts';

interface HesapFormuProps {
  duzenlenen: Hesap | null;
  gonderiliyor: boolean;
  onKaydet: (veri: {
    ad: string;
    tur: HesapTuru;
    acilisKurus: number;
    krediLimitiKurus: number | null;
  }) => Promise<void>;
  onIptal: () => void;
}

const TUR_ETIKETI: Record<HesapTuru, string> = {
  nakit: 'Nakit',
  banka: 'Banka',
  kredi: 'Kredi Kartı',
};

function kurusuFormMetnineCevir(kurus: number): string {
  const tl = Math.floor(kurus / 100);
  const kurusKismi = String(kurus % 100).padStart(2, '0');
  return `${tl},${kurusKismi}`;
}

function sifirVeyaPozitifKurus(metin: string): number | null {
  const temiz = metin.trim();
  if (temiz === '' || temiz === '0' || temiz === '0,0' || temiz === '0,00') {
    return 0;
  }
  return kurusaCevir(temiz);
}

export function HesapFormu({
  duzenlenen,
  gonderiliyor,
  onKaydet,
  onIptal,
}: HesapFormuProps) {
  const [ad, setAd] = useState(duzenlenen?.ad ?? '');
  const [tur, setTur] = useState<HesapTuru>(duzenlenen?.tur ?? 'nakit');
  const [acilisTutari, setAcilisTutari] = useState(
    duzenlenen ? kurusuFormMetnineCevir(duzenlenen.acilisKurus) : '0,00',
  );
  const [krediLimiti, setKrediLimiti] = useState(
    duzenlenen?.krediLimitiKurus
      ? kurusuFormMetnineCevir(duzenlenen.krediLimitiKurus)
      : '',
  );
  const [yerelHata, setYerelHata] = useState<string | null>(null);

  useEffect(() => {
    setAd(duzenlenen?.ad ?? '');
    setTur(duzenlenen?.tur ?? 'nakit');
    setAcilisTutari(
      duzenlenen ? kurusuFormMetnineCevir(duzenlenen.acilisKurus) : '0,00',
    );
    setKrediLimiti(
      duzenlenen?.krediLimitiKurus
        ? kurusuFormMetnineCevir(duzenlenen.krediLimitiKurus)
        : '',
    );
    setYerelHata(null);
  }, [duzenlenen]);

  async function formGonder(e: FormEvent) {
    e.preventDefault();
    if (gonderiliyor) return;
    setYerelHata(null);

    const acilisKurus = sifirVeyaPozitifKurus(acilisTutari);
    if (acilisKurus === null) {
      setYerelHata(
        'Açılış tutarı geçerli bir Türkçe tutar olmalıdır (ör. 1500,00).',
      );
      return;
    }

    let krediLimitiKurus: number | null = null;
    if (tur === 'kredi' && krediLimiti.trim() !== '') {
      krediLimitiKurus = kurusaCevir(krediLimiti);
      if (krediLimitiKurus === null) {
        setYerelHata('Kredi limiti pozitif geçerli bir tutar olmalıdır.');
        return;
      }
    }

    await onKaydet({
      ad: ad.trim(),
      tur,
      acilisKurus,
      krediLimitiKurus,
    });
  }

  return (
    <form className="hesap-form-kutu" onSubmit={formGonder}>
      {duzenlenen && (
        <div className="hesap-duzenleme-bandi" role="status">
          Düzenlenen hesap: <strong>{duzenlenen.ad}</strong> (
          {TUR_ETIKETI[duzenlenen.tur]}) — Hesap türü değiştirilemez.
        </div>
      )}

      {yerelHata && (
        <p className="hata-kutusu" role="alert">
          {yerelHata}
        </p>
      )}

      <label className="islem-filtre-alan">
        <span>Hesap Adı</span>
        <input
          type="text"
          value={ad}
          onChange={(e) => setAd(e.target.value)}
          required
          maxLength={100}
          placeholder="Ör. Vadesiz Banka"
        />
      </label>

      <label className="islem-filtre-alan">
        <span>Hesap Türü</span>
        <select
          value={tur}
          onChange={(e) => setTur(e.target.value as HesapTuru)}
          disabled={duzenlenen !== null}
        >
          <option value="nakit">Nakit</option>
          <option value="banka">Banka</option>
          <option value="kredi">Kredi Kartı</option>
        </select>
      </label>

      <label className="islem-filtre-alan">
        <span>
          {tur === 'kredi' ? 'Açılış Borcu (TL)' : 'Açılış Bakiyesi (TL)'}
        </span>
        <input
          type="text"
          inputMode="decimal"
          value={acilisTutari}
          onChange={(e) => setAcilisTutari(e.target.value)}
          placeholder="0,00"
          required
        />
      </label>

      {tur === 'kredi' && (
        <label className="islem-filtre-alan">
          <span>Kredi Limiti (TL, isteğe bağlı)</span>
          <input
            type="text"
            inputMode="decimal"
            value={krediLimiti}
            onChange={(e) => setKrediLimiti(e.target.value)}
            placeholder="Ör. 25000,00"
          />
        </label>
      )}

      <div className="tekrarlayan-form-eylem">
        <button type="submit" className="dugme-ana" disabled={gonderiliyor}>
          {gonderiliyor
            ? 'Kaydediliyor…'
            : duzenlenen
              ? 'Hesabı Güncelle'
              : '+ Yeni Hesap Ekle'}
        </button>
        {duzenlenen && (
          <button
            type="button"
            className="dugme-ikincil"
            disabled={gonderiliyor}
            onClick={onIptal}
          >
            Vazgeç
          </button>
        )}
      </div>
    </form>
  );
}
