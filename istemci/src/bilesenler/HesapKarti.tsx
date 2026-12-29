import { useState } from 'react';
import type { Hesap } from '../tipler.ts';
import { tlBicimle } from '../yardimcilar/paraFormat.ts';

interface HesapKartiProps {
  hesap: Hesap;
  seciliMi: boolean;
  islemSuruyor?: boolean;
  onDuzenle: (hesap: Hesap) => void;
  onSil: (hesapId: number) => Promise<void>;
  onGecmisGoster: (hesap: Hesap) => void;
}

const TUR_ETIKETI: Record<Hesap['tur'], string> = {
  nakit: 'Nakit',
  banka: 'Banka',
  kredi: 'Kredi',
};

export function HesapKarti({
  hesap,
  seciliMi,
  islemSuruyor = false,
  onDuzenle,
  onSil,
  onGecmisGoster,
}: HesapKartiProps) {
  const [silmeOnayiAcik, setSilmeOnayiAcik] = useState(false);
  const negatifMi = hesap.guncelBakiyeKurus < 0;
  const islemVar = hesap.islemSayisi > 0;

  return (
    <article
      className={`hesap-karti ${seciliMi ? 'hesap-secili' : ''}`}
    >
      <div className="hesap-karti-ust">
        <div>
          <h3>{hesap.ad}</h3>
          <div className="islem-uyari-satiri">
            <span className="rozet">{TUR_ETIKETI[hesap.tur]}</span>
            {islemVar && (
              <span className="rozet rozet-bilgi">
                {hesap.islemSayisi} işlem
              </span>
            )}
          </div>
        </div>
        <div className="hesap-tutar">
          <span className="hesap-tutar-etiket">Güncel Bakiye</span>
          <strong
            className={`hesap-tutar-deger ${
              negatifMi ? 'metin-tehlike' : ''
            }`}
          >
            {tlBicimle(hesap.guncelBakiyeKurus)}
          </strong>
        </div>
      </div>

      {silmeOnayiAcik && (
        <div className="onay-kutusu" role="group" aria-label="Silme onayı">
          <p>
            <strong>{hesap.ad}</strong> hesabı kalıcı olarak silinecektir. Bu
            işlem geri alınamaz.
          </p>
          <div className="eylem-grubu">
            <button
              type="button"
              className="dugme-tehlike dugme-kucuk"
              disabled={islemSuruyor}
              onClick={() => {
                setSilmeOnayiAcik(false);
                void onSil(hesap.id);
              }}
            >
              {islemSuruyor ? 'Siliniyor…' : 'Silmeyi Onayla'}
            </button>
            <button
              type="button"
              className="dugme-ikincil dugme-kucuk"
              disabled={islemSuruyor}
              onClick={() => setSilmeOnayiAcik(false)}
            >
              Vazgeç
            </button>
          </div>
        </div>
      )}

      <div className="hesap-karti-alt">
        <div className="eylem-grubu">
          <button
            type="button"
            className="dugme-ikincil dugme-kucuk"
            disabled={islemSuruyor}
            onClick={() => onGecmisGoster(hesap)}
          >
            Geçmiş İşlemler
          </button>
          <button
            type="button"
            className="dugme-ikincil dugme-kucuk"
            disabled={islemSuruyor}
            onClick={() => onDuzenle(hesap)}
          >
            Düzenle
          </button>
          <button
            type="button"
            className="dugme-tehlike dugme-kucuk"
            disabled={islemSuruyor || islemVar}
            title={
              islemVar
                ? 'İşlem geçmişi bulunan hesap, geçmiş raporları korumak için silinemez.'
                : 'Hesabı sil'
            }
            onClick={() => setSilmeOnayiAcik(true)}
          >
            {islemSuruyor ? 'Siliniyor…' : 'Sil'}
          </button>
        </div>
      </div>
    </article>
  );
}
