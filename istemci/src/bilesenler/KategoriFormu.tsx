import { useEffect, useState, type FormEvent } from 'react';
import type { Kategori, KategoriGirdi, KategoriTuru } from '../tipler.ts';

interface KategoriFormuProps {
  duzenlenen: Kategori | null;
  gonderiliyor: boolean;
  onKaydet: (veri: KategoriGirdi) => Promise<void>;
  onIptal: () => void;
}

export function KategoriFormu({
  duzenlenen,
  gonderiliyor,
  onKaydet,
  onIptal,
}: KategoriFormuProps) {
  const [ad, setAd] = useState(duzenlenen?.ad ?? '');
  const [tur, setTur] = useState<KategoriTuru>(duzenlenen?.tur ?? 'gider');

  useEffect(() => {
    setAd(duzenlenen?.ad ?? '');
    setTur(duzenlenen?.tur ?? 'gider');
  }, [duzenlenen]);

  async function formGonder(e: FormEvent) {
    e.preventDefault();
    await onKaydet({ ad: ad.trim(), tur });
    if (!duzenlenen) {
      setAd('');
    }
  }

  return (
    <form className="form-satiri" onSubmit={formGonder}>
      <input
        type="text"
        value={ad}
        onChange={(e) => setAd(e.target.value)}
        placeholder="Kategori adı"
        required
        maxLength={80}
      />
      <select
        value={tur}
        onChange={(e) => setTur(e.target.value as KategoriTuru)}
        aria-label="Kategori türü"
      >
        <option value="gider">Gider</option>
        <option value="gelir">Gelir</option>
      </select>
      <button type="submit" className="dugme-ana" disabled={gonderiliyor}>
        {duzenlenen ? 'Güncelle' : 'Kişisel Kategori Ekle'}
      </button>
      {duzenlenen && (
        <button type="button" className="dugme-ikincil" onClick={onIptal}>
          Vazgeç
        </button>
      )}
    </form>
  );
}
