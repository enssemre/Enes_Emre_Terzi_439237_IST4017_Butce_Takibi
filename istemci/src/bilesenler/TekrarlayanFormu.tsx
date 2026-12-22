import { useEffect, useMemo, useState, type FormEvent } from 'react';
import type {
  Hesap,
  HesapTuru,
  Kategori,
  TekrarlayanFormGirdi,
  TekrarlayanIslem,
} from '../tipler.ts';
import {
  kurusaCevir,
  kurusuGirdiMetnineCevir,
} from '../yardimcilar/paraFormat.ts';

interface TekrarlayanFormuProps {
  hesaplar: Hesap[];
  kategoriler: Kategori[];
  duzenlenen: TekrarlayanIslem | null;
  kaydetYukleniyor: boolean;
  onKaydet: (girdi: TekrarlayanFormGirdi) => Promise<void>;
  onIptal?: () => void;
}

function bugunTarih(): string {
  const simdi = new Date();
  const yil = simdi.getFullYear();
  const ay = String(simdi.getMonth() + 1).padStart(2, '0');
  const gun = String(simdi.getDate()).padStart(2, '0');
  return `${yil}-${ay}-${gun}`;
}

function hesapTuruEtiketi(tur: HesapTuru): string {
  if (tur === 'kredi') return 'Kredi Kartı';
  if (tur === 'banka') return 'Banka';
  return 'Nakit';
}

function kategoriTuruEtiketi(tur: 'gelir' | 'gider'): string {
  return tur === 'gelir' ? 'Gelir' : 'Gider';
}

export function TekrarlayanFormu({
  hesaplar,
  kategoriler,
  duzenlenen,
  kaydetYukleniyor,
  onKaydet,
  onIptal,
}: TekrarlayanFormuProps) {
  const [hesapId, setHesapId] = useState('');
  const [kategoriId, setKategoriId] = useState('');
  const [tutarMetni, setTutarMetni] = useState('');
  const [aciklama, setAciklama] = useState('');
  const [baslangicTarihi, setBaslangicTarihi] = useState(bugunTarih);
  const [yerelHata, setYerelHata] = useState<string | null>(null);

  useEffect(() => {
    if (duzenlenen) {
      setHesapId(
        duzenlenen.hesapId !== null
          ? String(duzenlenen.hesapId)
          : hesaplar[0]
            ? String(hesaplar[0].id)
            : '',
      );
      setKategoriId(String(duzenlenen.kategoriId));
      setTutarMetni(kurusuGirdiMetnineCevir(duzenlenen.tutarKurus));
      setAciklama(duzenlenen.aciklama);
      setBaslangicTarihi(duzenlenen.baslangicTarihi);
    } else {
      setHesapId(hesaplar[0] ? String(hesaplar[0].id) : '');
      const ilkGider = kategoriler.find((k) => k.tur === 'gider');
      setKategoriId(
        ilkGider
          ? String(ilkGider.id)
          : kategoriler[0]
            ? String(kategoriler[0].id)
            : '',
      );
      setTutarMetni('');
      setAciklama('');
      setBaslangicTarihi(bugunTarih());
    }
    setYerelHata(null);
  }, [duzenlenen, hesaplar, kategoriler]);

  const seciliHesap = useMemo(
    () => hesaplar.find((h) => String(h.id) === hesapId) ?? null,
    [hesapId, hesaplar],
  );

  const uygunKategoriler = useMemo(() => {
    if (seciliHesap?.tur === 'kredi') {
      return kategoriler.filter((k) => k.tur === 'gider');
    }
    return kategoriler;
  }, [kategoriler, seciliHesap]);

  useEffect(() => {
    if (
      uygunKategoriler.length > 0 &&
      !uygunKategoriler.some((k) => String(k.id) === kategoriId)
    ) {
      setKategoriId(String(uygunKategoriler[0].id));
    }
  }, [kategoriId, uygunKategoriler]);

  async function gonder(e: FormEvent) {
    e.preventDefault();
    if (kaydetYukleniyor) return;
    setYerelHata(null);
    if (!hesapId || !kategoriId) {
      setYerelHata('Aktif hesap ve kategori seçmelisiniz.');
      return;
    }
    const kurus = kurusaCevir(tutarMetni);
    if (kurus === null) {
      setYerelHata('Geçerli bir pozitif TL tutarı girin (ör. 1250,50).');
      return;
    }
    const temizAciklama = aciklama.trim();
    if (!temizAciklama) {
      setYerelHata('Açıklama alanı boş olamaz.');
      return;
    }

    await onKaydet({
      hesapId: Number(hesapId),
      kategoriId: Number(kategoriId),
      tutarKurus: kurus,
      aciklama: temizAciklama,
      baslangicTarihi: duzenlenen ? undefined : baslangicTarihi,
    });
    if (!duzenlenen) {
      setTutarMetni('');
      setAciklama('');
    }
  }

  return (
    <form onSubmit={gonder} className="tekrarlayan-form-kutu">
      {yerelHata && (
        <div className="hata-kutusu" role="alert">
          {yerelHata}
        </div>
      )}

      <div className="tekrarlayan-form-izgara">
        <label className="islem-filtre-alan tekrarlayan-aciklama-alan">
          <span>Açıklama (Kira, Abonelik vb.)</span>
          <input
            type="text"
            maxLength={255}
            placeholder="Örn. Ev kirası"
            value={aciklama}
            onChange={(e) => setAciklama(e.target.value)}
            required
          />
        </label>

        <label className="islem-filtre-alan">
          <span>Ödeme Kaynağı / Hesap</span>
          <select
            value={hesapId}
            onChange={(e) => setHesapId(e.target.value)}
            required
          >
            {hesaplar.map((h) => (
              <option key={h.id} value={h.id}>
                {h.ad} ({hesapTuruEtiketi(h.tur)})
              </option>
            ))}
          </select>
        </label>

        <label className="islem-filtre-alan">
          <span>Kategori</span>
          <select
            value={kategoriId}
            onChange={(e) => setKategoriId(e.target.value)}
            required
          >
            {uygunKategoriler.map((k) => (
              <option key={k.id} value={k.id}>
                {k.ad} ({kategoriTuruEtiketi(k.tur)})
              </option>
            ))}
          </select>
        </label>

        <label className="islem-filtre-alan">
          <span>Aylık Tutar (TL)</span>
          <input
            type="text"
            inputMode="decimal"
            placeholder="1250,00"
            value={tutarMetni}
            onChange={(e) => setTutarMetni(e.target.value)}
            required
          />
        </label>

        {!duzenlenen ? (
          <label className="islem-filtre-alan">
            <span>İlk Vade / Başlangıç</span>
            <input
              type="date"
              value={baslangicTarihi}
              onChange={(e) => setBaslangicTarihi(e.target.value)}
              required
            />
          </label>
        ) : (
          <label className="islem-filtre-alan">
            <span>Sıradaki Vade</span>
            <input type="text" value={duzenlenen.sonrakiTarih} disabled />
          </label>
        )}
      </div>

      {(seciliHesap?.tur === 'kredi' || duzenlenen) && (
        <div className="tekrarlayan-form-notlar">
          {seciliHesap?.tur === 'kredi' && (
            <p className="bilgi">
              Kredi kartı hesabında yalnızca gider kategorileri seçilebilir.
            </p>
          )}
          {duzenlenen && (
            <p className="bilgi">
              Şablonu veya ödeme kaynağını düzenlemek geçmişte oluşturulmuş
              işlemleri etkilemez.
            </p>
          )}
        </div>
      )}

      <div className="tekrarlayan-form-eylem">
        <button
          type="submit"
          className="dugme-ana"
          disabled={kaydetYukleniyor || hesaplar.length === 0}
        >
          {kaydetYukleniyor
            ? 'Kaydediliyor…'
            : duzenlenen
              ? 'Şablonu Güncelle'
              : '+ Tekrarlayan Şablon Ekle'}
        </button>
        {duzenlenen && onIptal && (
          <button
            type="button"
            className="dugme-ikincil"
            disabled={kaydetYukleniyor}
            onClick={onIptal}
          >
            Vazgeç
          </button>
        )}
      </div>
    </form>
  );
}
