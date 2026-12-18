import { useEffect, useState, type FormEvent } from 'react';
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
  }) => Promise<void>;
  onKapat: () => void;
}

function bugunIso(): string {
  return new Date().toISOString().slice(0, 10);
}

export function KrediOdemeFormu({
  ekstre,
  odemeHesaplari,
  gonderiliyor,
  onOde,
  onKapat,
}: KrediOdemeFormuProps) {
  const varsayilanTip: OdemeTipi =
    ekstre.kalanAsgariOdemeKurus > 0 ? 'asgari' : 'tam';
  const [odemeHesapId, setOdemeHesapId] = useState<string>(
    String(odemeHesaplari[0]?.id ?? ''),
  );
  const [odemeTipi, setOdemeTipi] = useState<OdemeTipi>(varsayilanTip);
  const [ozelTutarMetin, setOzelTutarMetin] = useState(
    ekstre.kalanAsgariOdemeKurus > 0
      ? kurusuGirdiMetnineCevir(ekstre.kalanAsgariOdemeKurus)
      : kurusuGirdiMetnineCevir(ekstre.kalanEkstreBorcuKurus),
  );
  const [tarih, setTarih] = useState(bugunIso());
  const [aciklama, setAciklama] = useState('');
  const [formHatasi, setFormHatasi] = useState<string | null>(null);

  useEffect(() => {
    setOdemeHesapId(String(odemeHesaplari[0]?.id ?? ''));
    const baslangicTip: OdemeTipi =
      ekstre.kalanAsgariOdemeKurus > 0 ? 'asgari' : 'tam';
    setOdemeTipi(baslangicTip);
    setOzelTutarMetin(
      ekstre.kalanAsgariOdemeKurus > 0
        ? kurusuGirdiMetnineCevir(ekstre.kalanAsgariOdemeKurus)
        : kurusuGirdiMetnineCevir(ekstre.kalanEkstreBorcuKurus),
    );
    setFormHatasi(null);
  }, [ekstre.id, ekstre.kalanAsgariOdemeKurus, ekstre.kalanEkstreBorcuKurus, odemeHesaplari]);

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
        : kurusaCevir(ozelTutarMetin) ?? 0;

  const yetersizBakiye =
    seciliHesap !== undefined &&
    tahminiTutar > 0 &&
    seciliHesap.guncelBakiyeKurus < tahminiTutar;
  const asgariAltiKalacak =
    tahminiTutar > 0 &&
    ekstre.odenenKurus + tahminiTutar < ekstre.asgariOdemeKurus;

  async function gonder(olay: FormEvent) {
    olay.preventDefault();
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
        setFormHatasi('Özel ödeme tutarını geçerli Türkçe ondalık biçiminde girin (ör. 1250,00).');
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
    <form className="form-yigini" onSubmit={(e) => void gonder(e)}>
      {formHatasi && <div className="hata-kutusu">{formHatasi}</div>}

      <p className="bilgi">
        <strong>{ekstre.krediHesapAdi}</strong> · {ekstre.donem} dönemi |
        Kalan ekstre borcu: <strong>{tlBicimle(ekstre.kalanEkstreBorcuKurus)}</strong> |
        Güncel kart borcu: <strong>{tlBicimle(ekstre.guncelKartBorcuKurus)}</strong> |
        Kalan asgari: <strong>{tlBicimle(ekstre.kalanAsgariOdemeKurus)}</strong>
      </p>

      {odemeHesaplari.length === 0 ? (
        <div className="hata-kutusu">
          Ödeme için aktif bir nakit veya banka hesabınız bulunmuyor. Önce
          Hesaplar sayfasından nakit/banka hesabı ekleyin.
        </div>
      ) : (
        <>
          <div className="form-satiri">
            <label className="form-alani">
              Ödeme Türü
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

            <label className="form-alani">
              Ödeme Kaynağı (Nakit / Banka)
              <select
                value={odemeHesapId}
                onChange={(e) => setOdemeHesapId(e.target.value)}
              >
                {odemeHesaplari.map((h) => (
                  <option key={h.id} value={h.id}>
                    {h.ad} ({h.tur}) — Bakiye: {tlBicimle(h.guncelBakiyeKurus)}
                  </option>
                ))}
              </select>
            </label>

            <label className="form-alani">
              Ödeme Tarihi
              <input
                type="date"
                value={tarih}
                onChange={(e) => setTarih(e.target.value)}
                required
              />
            </label>
          </div>

          {odemeTipi === 'ozel' && (
            <div className="form-satiri">
              <label className="form-alani">
                Özel Ödeme Tutarı (TL — en fazla {tlBicimle(azamiOdenebilir)})
                <input
                  type="text"
                  inputMode="decimal"
                  placeholder="ör. 1200,00"
                  value={ozelTutarMetin}
                  onChange={(e) => setOzelTutarMetin(e.target.value)}
                  required
                />
              </label>
            </div>
          )}

          <label className="form-alani">
            Açıklama (isteğe bağlı)
            <input
              type="text"
              maxLength={255}
              placeholder={`${ekstre.donem} dönemi kart ödemesi`}
              value={aciklama}
              onChange={(e) => setAciklama(e.target.value)}
            />
          </label>

          {yetersizBakiye && (
            <div className="hata-kutusu">
              Seçilen hesabın bakiyesi ({tlBicimle(seciliHesap.guncelBakiyeKurus)}) bu
              ödeme tutarı ({tlBicimle(tahminiTutar)}) için yetersizdir; ödeme
              yapılamaz ve kart borcunuz devam eder.
            </div>
          )}

          {!yetersizBakiye && asgariAltiKalacak && (
            <div className="onay-kutusu">
              Uyarı: Bu ödeme ile dönem içi toplam ödeme asgari ödeme
              tutarının ({tlBicimle(ekstre.asgariOdemeKurus)}) altında kalacaktır.
              Ödeme yine de kaydedilir ancak kalan borç devredebilir.
            </div>
          )}
        </>
      )}

      <div className="eylem-grubu">
        <button
          type="submit"
          className="dugme-ana"
          disabled={gonderiliyor || odemeHesaplari.length === 0}
        >
          {gonderiliyor ? 'Ödeme İşleniyor…' : 'Ödemeyi Kaydet'}
        </button>
        <button type="button" className="dugme-ikincil" onClick={onKapat}>
          Kapat
        </button>
      </div>
    </form>
  );
}
