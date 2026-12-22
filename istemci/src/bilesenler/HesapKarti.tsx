import { useState } from 'react';
import { Link } from 'react-router';
import type { Hesap } from '../tipler.ts';
import { tlBicimle } from '../yardimcilar/paraFormat.ts';

interface HesapKartiProps {
  hesap: Hesap;
  seciliMi: boolean;
  islemSuruyor?: boolean;
  onDuzenle: (hesap: Hesap) => void;
  onArsivle: (hesapId: number) => Promise<void>;
  onGeriYukle: (hesapId: number) => Promise<void>;
  onGecmisGoster: (hesap: Hesap) => void;
}

const TUR_ETIKETI: Record<Hesap['tur'], string> = {
  nakit: 'Nakit',
  banka: 'Banka',
  kredi: 'Kredi Kartı',
};

export function HesapKarti({
  hesap,
  seciliMi,
  islemSuruyor = false,
  onDuzenle,
  onArsivle,
  onGeriYukle,
  onGecmisGoster,
}: HesapKartiProps) {
  const [arsivOnayiAcik, setArsivOnayiAcik] = useState(false);

  const krediKullanim =
    hesap.krediKullanimYuzdesi !== null
      ? Math.min(100, Math.max(0, hesap.krediKullanimYuzdesi))
      : null;

  return (
    <article
      className={`hesap-karti ${hesap.arsivlendiMi ? 'hesap-arsivli' : ''} ${
        seciliMi ? 'hesap-secili' : ''
      }`}
    >
      <div className="hesap-karti-ust">
        <div>
          <h3>{hesap.ad}</h3>
          <div className="islem-uyari-satiri">
            <span className="rozet">{TUR_ETIKETI[hesap.tur]}</span>
            {hesap.eksiBakiyeMi && (
              <span className="rozet rozet-tehlike">Borç (Eksi Bakiye)</span>
            )}
            {hesap.arsivlendiMi && (
              <span className="rozet rozet-uyari">30 Gün Arşivde</span>
            )}
          </div>
        </div>
        <div className="hesap-tutar">
          {hesap.tur === 'kredi' ? (
            <>
              <span className="hesap-tutar-etiket">Güncel Kart Borcu</span>
              <strong
                className={`hesap-tutar-deger ${
                  hesap.borcKurus > 0 ? 'metin-tehlike' : ''
                }`}
              >
                {tlBicimle(hesap.borcKurus)}
              </strong>
            </>
          ) : (
            <>
              <span className="hesap-tutar-etiket">Güncel Bakiye</span>
              <strong
                className={`hesap-tutar-deger ${
                  hesap.eksiBakiyeMi ? 'metin-tehlike' : ''
                }`}
              >
                {tlBicimle(hesap.guncelBakiyeKurus)}
              </strong>
              {hesap.eksiBakiyeMi && (
                <small className="metin-tehlike">
                  Borç tutarı: {tlBicimle(hesap.borcKurus)}
                </small>
              )}
            </>
          )}
        </div>
      </div>

      {hesap.tur === 'kredi' && hesap.krediLimitiKurus !== null && (
        <div className="kredi-limit-kutusu">
          <div className="kredi-limit-metin">
            <span>Limit: {tlBicimle(hesap.krediLimitiKurus)}</span>
            <span>Kullanım: %{hesap.krediKullanimYuzdesi ?? 0}</span>
          </div>
          <div
            className="cubuk"
            aria-label={`Kredi kullanımı yüzde ${hesap.krediKullanimYuzdesi ?? 0}`}
          >
            <div
              className={`cubuk-dolu ${
                (hesap.krediKullanimYuzdesi ?? 0) >= 100
                  ? 'asildi'
                  : (hesap.krediKullanimYuzdesi ?? 0) >= 80
                    ? 'uyari'
                    : 'normal'
              }`}
              style={{ width: `${krediKullanim ?? 0}%` }}
            />
          </div>
        </div>
      )}

      {hesap.arsivlendiMi && hesap.kaliciSilmeZamani && (
        <p className="bilgi hesap-arsiv-notu">
          Kalıcı silme tarihi:{' '}
          <strong>{hesap.kaliciSilmeZamani.slice(0, 10)}</strong> (yeni işlem
          yapılamaz, geçmiş görüntülenebilir).
        </p>
      )}

      {arsivOnayiAcik && (
        <div className="onay-kutusu" role="group" aria-label="Arşivleme onayı">
          <p>
            Bu hesap 30 gün arşive alınacak; süre dolduğunda işlem geçmişi ve
            bağlı kayıtlarıyla birlikte kalıcı olarak silinecektir.
          </p>
          <div className="eylem-grubu">
            <button
              type="button"
              className="dugme-tehlike dugme-kucuk"
              disabled={islemSuruyor}
              onClick={() => {
                setArsivOnayiAcik(false);
                void onArsivle(hesap.id);
              }}
            >
              {islemSuruyor ? 'Arşivleniyor…' : 'Arşive Almayı Onayla'}
            </button>
            <button
              type="button"
              className="dugme-ikincil dugme-kucuk"
              disabled={islemSuruyor}
              onClick={() => setArsivOnayiAcik(false)}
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
          {!hesap.arsivlendiMi ? (
            <>
              {hesap.tur === 'kredi' && (
                <Link
                  to={`/kredi-kartlari?hesapId=${hesap.id}`}
                  className="dugme-ana dugme-kucuk baglanti-ikincil"
                >
                  Ekstre / Ödeme
                </Link>
              )}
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
                disabled={islemSuruyor}
                onClick={() => setArsivOnayiAcik(true)}
              >
                {islemSuruyor ? 'Arşivleniyor…' : 'Arşive Al'}
              </button>
            </>
          ) : (
            <button
              type="button"
              className="dugme-ana dugme-kucuk"
              disabled={islemSuruyor}
              onClick={() => void onGeriYukle(hesap.id)}
            >
              {islemSuruyor ? 'Geri Yükleniyor…' : 'Geri Yükle'}
            </button>
          )}
        </div>
      </div>
    </article>
  );
}
