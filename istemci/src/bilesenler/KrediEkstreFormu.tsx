import { useEffect, useState, type FormEvent } from 'react';
import type { Hesap, KrediEkstre } from '../tipler.ts';
import {
  bpGirdiMetnineCevir,
  faizOraniBpCevir,
  kurusuGirdiMetnineCevir,
  sifirVeyaPozitifKurusaCevir,
  tlBicimle,
} from '../yardimcilar/paraFormat.ts';

interface KrediEkstreFormuProps {
  krediKartlari: Hesap[];
  seciliKartId: number | null;
  sonDevredenBorcKurus?: number;
  duzenlenen: KrediEkstre | null;
  gonderiliyor: boolean;
  onKaydet: (veri: {
    krediHesapId: number;
    donem: string;
    ekstreBorcuKurus: number;
    asgariOdemeKurus: number;
    sonOdemeTarihi: string;
    aylikFaizOraniBp: number;
  }) => Promise<boolean>;
  onIptal: () => void;
}

function bugununAyi(): string {
  const simdi = new Date();
  return `${simdi.getFullYear()}-${String(simdi.getMonth() + 1).padStart(2, '0')}`;
}

function varsayilanSonOdemeTarihi(ay: string): string {
  return `${ay}-20`;
}

export function KrediEkstreFormu({
  krediKartlari,
  seciliKartId,
  sonDevredenBorcKurus = 0,
  duzenlenen,
  gonderiliyor,
  onKaydet,
  onIptal,
}: KrediEkstreFormuProps) {
  const [krediHesapId, setKrediHesapId] = useState<string>(
    seciliKartId ? String(seciliKartId) : String(krediKartlari[0]?.id ?? ''),
  );
  const [donem, setDonem] = useState(bugununAyi);
  const [ekstreBorcuMetin, setEkstreBorcuMetin] = useState('');
  const [asgariOdemeMetin, setAsgariOdemeMetin] = useState('');
  const [sonOdemeTarihi, setSonOdemeTarihi] = useState(() =>
    varsayilanSonOdemeTarihi(bugununAyi()),
  );
  const [faizOraniMetin, setFaizOraniMetin] = useState('3,00');
  const [formHatasi, setFormHatasi] = useState<string | null>(null);

  useEffect(() => {
    if (duzenlenen) {
      setKrediHesapId(String(duzenlenen.krediHesapId));
      setDonem(duzenlenen.donem);
      setEkstreBorcuMetin(kurusuGirdiMetnineCevir(duzenlenen.ekstreBorcuKurus));
      setAsgariOdemeMetin(kurusuGirdiMetnineCevir(duzenlenen.asgariOdemeKurus));
      setSonOdemeTarihi(duzenlenen.sonOdemeTarihi);
      setFaizOraniMetin(bpGirdiMetnineCevir(duzenlenen.aylikFaizOraniBp));
      setFormHatasi(null);
      return;
    }

    const guncelAy = bugununAyi();
    setKrediHesapId(seciliKartId ? String(seciliKartId) : '');
    setDonem(guncelAy);
    setEkstreBorcuMetin('');
    setAsgariOdemeMetin('');
    setSonOdemeTarihi(varsayilanSonOdemeTarihi(guncelAy));
    setFaizOraniMetin('3,00');
    setFormHatasi(null);
  }, [duzenlenen, seciliKartId]);

  const finansalAlanlarKilitli = Boolean(duzenlenen?.faizUygulandiMi);
  const seciliKart = krediKartlari.find(
    (kart) => String(kart.id) === krediHesapId,
  );
  const azamiEkstreBorcu = seciliKart
    ? seciliKart.borcKurus + (duzenlenen ? duzenlenen.odenenKurus : 0)
    : null;

  async function gonder(olay: FormEvent) {
    olay.preventDefault();
    if (gonderiliyor) return;
    setFormHatasi(null);

    const hesapId = Number(krediHesapId);
    if (!Number.isInteger(hesapId) || hesapId <= 0) {
      setFormHatasi('Lütfen bir kredi kartı hesabı seçin.');
      return;
    }
    if (!/^\d{4}-\d{2}$/.test(donem.trim())) {
      setFormHatasi('Dönem YYYY-AA biçiminde olmalıdır.');
      return;
    }
    if (!/^\d{4}-\d{2}-\d{2}$/.test(sonOdemeTarihi.trim())) {
      setFormHatasi('Son ödeme tarihi YYYY-AA-GG biçiminde olmalıdır.');
      return;
    }

    const ekstreBorcuKurus = sifirVeyaPozitifKurusaCevir(ekstreBorcuMetin);
    if (ekstreBorcuKurus === null) {
      setFormHatasi(
        'Ekstre borcunu geçerli Türkçe ondalık biçiminde girin (ör. 2500,00).',
      );
      return;
    }
    if (
      !finansalAlanlarKilitli &&
      azamiEkstreBorcu !== null &&
      ekstreBorcuKurus > azamiEkstreBorcu
    ) {
      setFormHatasi(
        azamiEkstreBorcu === 0
          ? 'Güncel borcu bulunmayan kredi kartına pozitif ekstre borcu girilemez.'
          : `Ekstre borcu güncel kart borcu tutarını (${tlBicimle(azamiEkstreBorcu)}) aşamaz.`,
      );
      return;
    }

    const asgariOdemeKurus = sifirVeyaPozitifKurusaCevir(asgariOdemeMetin);
    if (asgariOdemeKurus === null) {
      setFormHatasi(
        'Asgari ödeme tutarını geçerli Türkçe ondalık biçiminde girin (ör. 500,00).',
      );
      return;
    }
    if (asgariOdemeKurus > ekstreBorcuKurus) {
      setFormHatasi('Asgari ödeme tutarı ekstre borcundan büyük olamaz.');
      return;
    }

    const aylikFaizOraniBp = faizOraniBpCevir(faizOraniMetin);
    if (aylikFaizOraniBp === null) {
      setFormHatasi(
        'Aylık faiz oranını %0,00 ile %100,00 arasında girin (ör. 3,50).',
      );
      return;
    }

    const basarili = await onKaydet({
      krediHesapId: hesapId,
      donem: donem.trim(),
      ekstreBorcuKurus,
      asgariOdemeKurus,
      sonOdemeTarihi: sonOdemeTarihi.trim(),
      aylikFaizOraniBp,
    });

    if (basarili && !duzenlenen) {
      setEkstreBorcuMetin('');
      setAsgariOdemeMetin('');
    }
  }

  return (
    <form className="kredi-form-kutu" onSubmit={(e) => void gonder(e)}>
      {formHatasi && (
        <div className="hata-kutusu" role="alert">
          {formHatasi}
        </div>
      )}
      {seciliKart && !finansalAlanlarKilitli && (
        <p className="bilgi kredi-form-notu">
          İzin verilen azami ekstre borcu:{' '}
          <strong>{tlBicimle(azamiEkstreBorcu ?? 0)}</strong>
          {sonDevredenBorcKurus > 0 &&
            ` (önceki dönemden devreden borç en az ${tlBicimle(sonDevredenBorcKurus)})`}
          .
        </p>
      )}
      {duzenlenen?.faizUygulandiMi && (
        <div className="onay-kutusu" role="status">
          Bu ekstre faizle sonraki döneme devrettiği için ekstre borcu (
          {tlBicimle(duzenlenen.ekstreBorcuKurus)}), asgari ödeme ve faiz oranı
          kilitlidir; yalnızca son ödeme tarihi güncellenebilir.
        </div>
      )}

      <div className="kredi-ekstre-form-izgara">
        <label className="islem-filtre-alan">
          <span>Kredi Kartı</span>
          <select
            value={krediHesapId}
            disabled={Boolean(duzenlenen)}
            onChange={(e) => setKrediHesapId(e.target.value)}
          >
            {krediKartlari.map((kart) => (
              <option key={kart.id} value={kart.id}>
                {kart.ad} (Borç: {tlBicimle(kart.borcKurus)})
              </option>
            ))}
          </select>
        </label>

        <label className="islem-filtre-alan">
          <span>Dönem (YYYY-AA)</span>
          <input
            type="month"
            value={donem}
            disabled={Boolean(duzenlenen)}
            onChange={(e) => setDonem(e.target.value)}
            required
          />
        </label>

        <label className="islem-filtre-alan">
          <span>Son Ödeme Tarihi</span>
          <input
            type="date"
            value={sonOdemeTarihi}
            onChange={(e) => setSonOdemeTarihi(e.target.value)}
            required
          />
        </label>

        <label className="islem-filtre-alan">
          <span>Ekstre Borcu (TL)</span>
          <input
            type="text"
            inputMode="decimal"
            placeholder="ör. 4500,00"
            value={ekstreBorcuMetin}
            disabled={finansalAlanlarKilitli}
            onChange={(e) => setEkstreBorcuMetin(e.target.value)}
            required
          />
        </label>

        <label className="islem-filtre-alan">
          <span>Asgari Ödeme (TL)</span>
          <input
            type="text"
            inputMode="decimal"
            placeholder="ör. 900,00"
            value={asgariOdemeMetin}
            disabled={finansalAlanlarKilitli}
            onChange={(e) => setAsgariOdemeMetin(e.target.value)}
            required
          />
        </label>

        <label className="islem-filtre-alan">
          <span>Aylık Faiz Oranı (%)</span>
          <input
            type="text"
            inputMode="decimal"
            placeholder="ör. 3,00"
            value={faizOraniMetin}
            disabled={finansalAlanlarKilitli}
            onChange={(e) => setFaizOraniMetin(e.target.value)}
            required
          />
        </label>
      </div>

      <div className="tekrarlayan-form-eylem">
        <button type="submit" className="dugme-ana" disabled={gonderiliyor}>
          {gonderiliyor
            ? 'Kaydediliyor…'
            : duzenlenen
              ? 'Ekstreyi Güncelle'
              : 'Ekstreyi Kaydet'}
        </button>
        <button
          type="button"
          className="dugme-ikincil"
          disabled={gonderiliyor}
          onClick={onIptal}
        >
          Vazgeç
        </button>
      </div>
    </form>
  );
}
