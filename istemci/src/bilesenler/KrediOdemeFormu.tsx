import { useEffect, useState, type FormEvent } from 'react';
import { Link } from 'react-router';
import type { Hesap, KrediEkstre, OdemeTipi } from '../tipler.ts';
import {
  kurusaCevir,
  kurusuGirdiMetnineCevir,
  tlBicimle,
} from '../yardimcilar/paraFormat.ts';

interface KrediOdemeFormuProps {
  ekstre: KrediEkstre;
  odemeHesaplari: Hesap[];
  gonderiliyor: boolean;
  onOde: (veri: {
    odemeHesapId: number;
    odemeTipi: OdemeTipi;
    tutarKurus: number | null;
    tarih: string;
    aciklama: string;
  }) => Promise<boolean>;
  onKapat: () => void;
}

function bugunIso(): string {
  const simdi = new Date();
  const yil = simdi.getFullYear();
  const ay = String(simdi.getMonth() + 1).padStart(2, '0');
  const gun = String(simdi.getDate()).padStart(2, '0');
  return `${yil}-${ay}-${gun}`;
}

function odemeKaynagiTuruEtiketi(tur: Hesap['tur']): string {
  return tur === 'banka' ? 'Banka' : 'Nakit';
}

export function KrediOdemeFormu({
  ekstre,
  odemeHesaplari,
  gonderiliyor,
  onOde,
  onKapat,
}: KrediOdemeFormuProps) {
  const [odemeHesapId, setOdemeHesapId] = useState<string>(
    String(odemeHesaplari[0]?.id ?? ''),
  );
  const [odemeTipi, setOdemeTipi] = useState<OdemeTipi>(
    ekstre.kalanAsgariOdemeKurus > 0 ? 'asgari' : 'tam',
  );
  const [ozelTutarMetin, setOzelTutarMetin] = useState(
    ekstre.kalanAsgariOdemeKurus > 0
      ? kurusuGirdiMetnineCevir(ekstre.kalanAsgariOdemeKurus)
      : kurusuGirdiMetnineCevir(ekstre.kalanEkstreBorcuKurus),
  );
  const [tarih, setTarih] = useState(bugunIso);
  const [aciklama, setAciklama] = useState('');
  const [formHatasi, setFormHatasi] = useState<string | null>(null);

  // Form alanları yalnızca farklı bir ekstre seçildiğinde sıfırlanır;
  // başarısız ödeme sonrasında kullanıcının girdiği bilgiler korunur.
  useEffect(() => {
    const baslangicTip: OdemeTipi =
      ekstre.kalanAsgariOdemeKurus > 0 ? 'asgari' : 'tam';
    setOdemeTipi(baslangicTip);
    setOzelTutarMetin(
      ekstre.kalanAsgariOdemeKurus > 0
        ? kurusuGirdiMetnineCevir(ekstre.kalanAsgariOdemeKurus)
        : kurusuGirdiMetnineCevir(ekstre.kalanEkstreBorcuKurus),
    );
    setTarih(bugunIso());
    setAciklama('');
    setFormHatasi(null);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ekstre.id]);

  // Seçili ödeme kaynağı boşsa veya listeden kalkmışsa ilk uygun hesabı seç.
  useEffect(() => {
    setOdemeHesapId((mevcut) => {
      if (mevcut && odemeHesaplari.some((h) => String(h.id) === mevcut)) {
        return mevcut;
      }
      return String(odemeHesaplari[0]?.id ?? '');
    });
  }, [odemeHesaplari]);

  const seciliHesap = odemeHesaplari.find(
    (h) => String(h.id) === odemeHesapId,
  );
  const azamiOdenebilir = Math.min(
    ekstre.kalanEkstreBorcuKurus,
    ekstre.guncelKartBorcuKurus,
  );

  const tahminiTutar =
    odemeTipi === 'asgari'
      ? Math.min(ekstre.kalanAsgariOdemeKurus, ekstre.guncelKartBorcuKurus)
      : odemeTipi === 'tam'
        ? azamiOdenebilir
        : (kurusaCevir(ozelTutarMetin) ?? 0);

  const yetersizBakiye =
    seciliHesap !== undefined &&
    tahminiTutar > 0 &&
    seciliHesap.guncelBakiyeKurus < tahminiTutar;
  const asgariAltiKalacak =
    tahminiTutar > 0 &&
    ekstre.odenenKurus + tahminiTutar < ekstre.asgariOdemeKurus;

  async function gonder(olay: FormEvent) {
    olay.preventDefault();
    if (gonderiliyor) return;
    setFormHatasi(null);

    const hesapId = Number(odemeHesapId);
    if (!Number.isInteger(hesapId) || hesapId <= 0) {
      setFormHatasi('Ödeme yapılacak nakit veya banka hesabını seçin.');
      return;
    }
    if (!/^\d{4}-\d{2}-\d{2}$/.test(tarih.trim())) {
      setFormHatasi('Ödeme tarihi YYYY-AA-GG biçiminde olmalıdır.');
      return;
    }

    let tutarKurus: number | null = null;
    if (odemeTipi === 'ozel') {
      tutarKurus = kurusaCevir(ozelTutarMetin);
      if (tutarKurus === null) {
        setFormHatasi(
          'Özel ödeme tutarını geçerli Türkçe ondalık biçiminde girin (ör. 1250,00).',
        );
        return;
      }
      if (tutarKurus > ekstre.kalanEkstreBorcuKurus) {
        setFormHatasi(
          `Özel ödeme tutarı kalan ekstre borcunu (${tlBicimle(ekstre.kalanEkstreBorcuKurus)}) aşamaz.`,
        );
        return;
      }
      if (tutarKurus > ekstre.guncelKartBorcuKurus) {
        setFormHatasi(
          `Özel ödeme tutarı güncel kredi kartı borcunu (${tlBicimle(ekstre.guncelKartBorcuKurus)}) aşamaz.`,
        );
        return;
      }
    }

    await onOde({
      odemeHesapId: hesapId,
      odemeTipi,
      tutarKurus,
      tarih: tarih.trim(),
      aciklama: aciklama.trim(),
    });
  }

  return (
    <form className="kredi-form-kutu" onSubmit={(e) => void gonder(e)}>
      <dl className="kredi-odeme-ozet">
        <div>
          <dt>Kalan Ekstre Borcu</dt>
          <dd className="metin-tehlike">
            {tlBicimle(ekstre.kalanEkstreBorcuKurus)}
          </dd>
        </div>
        <div>
          <dt>Güncel Kart Borcu</dt>
          <dd>{tlBicimle(ekstre.guncelKartBorcuKurus)}</dd>
        </div>
        <div>
          <dt>Kalan Asgari</dt>
          <dd>{tlBicimle(ekstre.kalanAsgariOdemeKurus)}</dd>
        </div>
      </dl>

      {formHatasi && (
        <div className="hata-kutusu" role="alert">
          {formHatasi}
        </div>
      )}

      {odemeHesaplari.length === 0 ? (
        <div className="hata-kutusu" role="alert">
          Ödeme için aktif bir nakit veya banka hesabınız bulunmuyor. Önce{' '}
          <Link to="/hesaplar">Hesaplar</Link> sayfasından nakit veya banka
          hesabı ekleyin.
        </div>
      ) : (
        <>
          <label className="islem-filtre-alan">
            <span>Ödeme Seçeneği</span>
            <select
              value={odemeTipi}
              onChange={(e) => setOdemeTipi(e.target.value as OdemeTipi)}
            >
              <option
                value="asgari"
                disabled={ekstre.kalanAsgariOdemeKurus === 0}
              >
                Asgari Ödeme ({tlBicimle(ekstre.kalanAsgariOdemeKurus)})
              </option>
              <option
                value="tam"
                disabled={ekstre.kalanEkstreBorcuKurus === 0}
              >
                Tam Ödeme ({tlBicimle(azamiOdenebilir)})
              </option>
              <option value="ozel">Özel Tutar</option>
            </select>
          </label>

          {odemeTipi === 'ozel' && (
            <label className="islem-filtre-alan">
              <span>
                Özel Ödeme Tutarı (TL — en fazla {tlBicimle(azamiOdenebilir)})
              </span>
              <input
                type="text"
                inputMode="decimal"
                placeholder="ör. 1200,00"
                value={ozelTutarMetin}
                onChange={(e) => setOzelTutarMetin(e.target.value)}
                required
              />
            </label>
          )}

          <label className="islem-filtre-alan">
            <span>Ödeme Kaynağı (Nakit / Banka)</span>
            <select
              value={odemeHesapId}
              onChange={(e) => setOdemeHesapId(e.target.value)}
            >
              {odemeHesaplari.map((h) => (
                <option key={h.id} value={h.id}>
                  {h.ad} ({odemeKaynagiTuruEtiketi(h.tur)}) — Bakiye:{' '}
                  {tlBicimle(h.guncelBakiyeKurus)}
                </option>
              ))}
            </select>
          </label>

          <label className="islem-filtre-alan">
            <span>Ödeme Tarihi</span>
            <input
              type="date"
              value={tarih}
              onChange={(e) => setTarih(e.target.value)}
              required
            />
          </label>

          <label className="islem-filtre-alan">
            <span>Açıklama (isteğe bağlı)</span>
            <input
              type="text"
              maxLength={255}
              placeholder={`${ekstre.donem} dönemi kart ödemesi`}
              value={aciklama}
              onChange={(e) => setAciklama(e.target.value)}
            />
          </label>

          {yetersizBakiye && (
            <div className="hata-kutusu" role="alert">
              Seçilen hesabın bakiyesi (
              {tlBicimle(seciliHesap.guncelBakiyeKurus)}) bu ödeme tutarı (
              {tlBicimle(tahminiTutar)}) için yetersizdir; ödeme yapılamaz ve
              kart borcunuz devam eder.
            </div>
          )}

          {!yetersizBakiye && asgariAltiKalacak && (
            <div className="onay-kutusu" role="status">
              Uyarı: Bu ödeme ile dönem içi toplam ödeme asgari ödeme tutarının
              ({tlBicimle(ekstre.asgariOdemeKurus)}) altında kalacaktır. Ödeme
              yine de kaydedilir ancak kalan borç sonraki döneme devredebilir.
            </div>
          )}
        </>
      )}

      <div className="tekrarlayan-form-eylem">
        <button
          type="submit"
          className="dugme-ana"
          disabled={gonderiliyor || odemeHesaplari.length === 0}
        >
          {gonderiliyor ? 'Ödeme İşleniyor…' : 'Ödemeyi Kaydet'}
        </button>
        <button
          type="button"
          className="dugme-ikincil"
          disabled={gonderiliyor}
          onClick={onKapat}
        >
          Kapat
        </button>
      </div>
    </form>
  );
}
