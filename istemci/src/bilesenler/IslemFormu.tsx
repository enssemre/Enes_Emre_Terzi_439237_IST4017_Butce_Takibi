import { useState, type FormEvent } from 'react';
import type { Hesap, Islem, IslemGirdi, Kategori, KategoriTuru } from '../tipler.ts';
import {
  kurusaCevir,
  kurusuGirdiMetnineCevir,
} from '../yardimcilar/paraFormat.ts';

interface IslemFormuProps {
  mevcutIslem: Islem | null;
  varsayilanTur?: KategoriTuru | null;
  hesaplar: Hesap[];
  kategoriler: Kategori[];
  gonderiliyor: boolean;
  onKaydet: (veri: IslemGirdi) => Promise<void>;
  onIptal: () => void;
}

function bugununTarihi(): string {
  const simdi = new Date();
  const yil = simdi.getFullYear();
  const ay = String(simdi.getMonth() + 1).padStart(2, '0');
  const gun = String(simdi.getDate()).padStart(2, '0');
  return `${yil}-${ay}-${gun}`;
}

export function IslemFormu({
  mevcutIslem,
  varsayilanTur = null,
  hesaplar,
  kategoriler,
  gonderiliyor,
  onKaydet,
  onIptal,
}: IslemFormuProps) {
  const varsayilanHesap =
    varsayilanTur === 'gelir'
      ? (hesaplar.find((h) => h.tur !== 'kredi') ?? hesaplar[0])
      : hesaplar[0];
  const varsayilanKategori = varsayilanTur
    ? (kategoriler.find((k) => k.tur === varsayilanTur) ?? kategoriler[0])
    : kategoriler[0];

  const [hesapId, setHesapId] = useState<string>(
    mevcutIslem && mevcutIslem.hesapId !== null
      ? String(mevcutIslem.hesapId)
      : varsayilanHesap
        ? String(varsayilanHesap.id)
        : '',
  );
  const [kategoriId, setKategoriId] = useState<string>(
    mevcutIslem && mevcutIslem.kategoriId !== null
      ? String(mevcutIslem.kategoriId)
      : varsayilanKategori
        ? String(varsayilanKategori.id)
        : '',
  );
  const [tutarMetin, setTutarMetin] = useState<string>(
    mevcutIslem ? kurusuGirdiMetnineCevir(mevcutIslem.tutarKurus) : '',
  );
  const [tarih, setTarih] = useState<string>(
    mevcutIslem ? mevcutIslem.tarih : bugununTarihi(),
  );
  const [aciklama, setAciklama] = useState<string>(
    mevcutIslem ? mevcutIslem.aciklama : '',
  );
  const [yerelHata, setYerelHata] = useState<string | null>(null);

  const seciliKategori = kategoriler.find((k) => String(k.id) === kategoriId);

  async function formGonder(e: FormEvent) {
    e.preventDefault();
    setYerelHata(null);

    if (!hesapId || !kategoriId) {
      setYerelHata('Aktif bir hesap ve aktif bir kategori seçmelisiniz.');
      return;
    }

    const tutarKurus = kurusaCevir(tutarMetin);
    if (tutarKurus === null) {
      setYerelHata(
        'Geçerli ve pozitif bir Türkçe tutar girin (ör. 1200,50).',
      );
      return;
    }

    await onKaydet({
      hesapId: Number(hesapId),
      kategoriId: Number(kategoriId),
      tutarKurus,
      tarih,
      aciklama: aciklama.trim(),
    });
  }

  return (
    <form className="form-yigini" onSubmit={formGonder}>
      {yerelHata && (
        <p className="hata-kutusu" role="alert">
          {yerelHata}
        </p>
      )}
      <label className="form-alani">
        <span>Hesap</span>
        <select
          value={hesapId}
          onChange={(e) => setHesapId(e.target.value)}
          required
        >
          <option value="">Hesap seçin</option>
          {hesaplar.map((h) => (
            <option key={h.id} value={h.id}>
              {h.ad} ({h.tur})
            </option>
          ))}
        </select>
      </label>

      <label className="form-alani">
        <span>Kategori (İşlem türü kategoriden belirlenir)</span>
        <select
          value={kategoriId}
          onChange={(e) => setKategoriId(e.target.value)}
          required
        >
          <option value="">Kategori seçin</option>
          {kategoriler.map((k) => (
            <option key={k.id} value={k.id}>
              {k.ad} ({k.tur})
            </option>
          ))}
        </select>
      </label>

      {seciliKategori && (
        <p className="bilgi">
          İşlem türü: <strong>{seciliKategori.tur.toUpperCase()}</strong>
        </p>
      )}

      <label className="form-alani">
        <span>Tutar (TL, ör. 12,50)</span>
        <input
          type="text"
          value={tutarMetin}
          onChange={(e) => setTutarMetin(e.target.value)}
          placeholder="12,50"
          required
        />
      </label>

      <label className="form-alani">
        <span>Tarih</span>
        <input
          type="date"
          value={tarih}
          onChange={(e) => setTarih(e.target.value)}
          required
        />
      </label>

      <label className="form-alani">
        <span>Açıklama</span>
        <input
          type="text"
          value={aciklama}
          onChange={(e) => setAciklama(e.target.value)}
          maxLength={255}
          placeholder="Ör. Market alışverişi"
        />
      </label>

      <div className="eylem-grubu">
        <button type="submit" className="dugme-ana" disabled={gonderiliyor}>
          {gonderiliyor
            ? 'Kaydediliyor…'
            : mevcutIslem
              ? 'İşlemi Güncelle'
              : 'İşlemi Kaydet'}
        </button>
        <button type="button" className="dugme-ikincil" onClick={onIptal}>
          Vazgeç
        </button>
      </div>
    </form>
  );
}
