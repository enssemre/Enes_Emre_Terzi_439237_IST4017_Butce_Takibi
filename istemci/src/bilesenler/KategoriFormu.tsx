import { useEffect, useState, type FormEvent } from 'react';
import type { Kategori, KategoriGirdi, KategoriTuru } from '../tipler.ts';

interface KategoriFormuProps {
  duzenlenen: Kategori | null;
  varsayilanTur: KategoriTuru;
  gonderiliyor: boolean;
  onKaydet: (veri: KategoriGirdi) => Promise<boolean>;
  onIptal: () => void;
}

export function KategoriFormu({
  duzenlenen,
  varsayilanTur,
  gonderiliyor,
  onKaydet,
  onIptal,
}: KategoriFormuProps) {
  const [ad, setAd] = useState(duzenlenen?.ad ?? '');
  const [tur, setTur] = useState<KategoriTuru>(duzenlenen?.tur ?? varsayilanTur);
  const [yerelHata, setYerelHata] = useState<string | null>(null);

  useEffect(() => {
    if (duzenlenen) {
      setAd(duzenlenen.ad);
      setTur(duzenlenen.tur);
    } else {
      setAd('');
      setTur(varsayilanTur);
    }
    setYerelHata(null);
    // varsayilanTur değişimi aşağıda ayrı efektte ele alınır;
    // düzenleme sırasında sekme değişimi form bilgilerini sıfırlamaz.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [duzenlenen]);

  useEffect(() => {
    if (duzenlenen === null) {
      setTur(varsayilanTur);
    }
  }, [duzenlenen, varsayilanTur]);

  async function formGonder(e: FormEvent) {
    e.preventDefault();
    if (gonderiliyor) return;
    setYerelHata(null);

    const temizAd = ad.trim();
    if (!temizAd) {
      setYerelHata('Kategori adı boş olamaz.');
      return;
    }

    const basarili = await onKaydet({ ad: temizAd, tur });
    if (basarili && !duzenlenen) {
      setAd('');
    }
  }

  return (
    <form className="hesap-form-kutu" onSubmit={(e) => void formGonder(e)}>
      {duzenlenen && (
        <div className="hesap-duzenleme-bandi" role="status">
          Düzenlenen kategori: <strong>{duzenlenen.ad}</strong> (
          {duzenlenen.tur === 'gelir' ? 'Gelir' : 'Gider'})
        </div>
      )}

      {yerelHata && (
        <p className="hata-kutusu" role="alert">
          {yerelHata}
        </p>
      )}

      <label className="islem-filtre-alan">
        <span>Kategori Adı</span>
        <input
          type="text"
          value={ad}
          onChange={(e) => setAd(e.target.value)}
          placeholder={tur === 'gelir' ? 'Ör. Ek Ders' : 'Ör. Giyim'}
          required
          maxLength={80}
        />
      </label>

      <label className="islem-filtre-alan">
        <span>Kategori Türü</span>
        <select
          value={tur}
          onChange={(e) => setTur(e.target.value as KategoriTuru)}
          aria-label="Kategori türü"
        >
          <option value="gider">Gider</option>
          <option value="gelir">Gelir</option>
        </select>
      </label>

      {duzenlenen && (
        <p className="bilgi form-yardim-notu">
          Bağlı bütçesi olan bir kategorinin türü değiştirilemez.
        </p>
      )}

      <div className="tekrarlayan-form-eylem">
        <button type="submit" className="dugme-ana" disabled={gonderiliyor}>
          {gonderiliyor
            ? 'Kaydediliyor…'
            : duzenlenen
              ? 'Kategoriyi Güncelle'
              : '+ Kişisel Kategori Ekle'}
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
