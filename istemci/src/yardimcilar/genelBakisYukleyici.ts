import type { GenelBakis } from '../tipler.ts';

export interface GenelBakisDurumu {
  ay: string;
  veri: GenelBakis | null;
  yukleniyor: boolean;
  hata: string | null;
}

export type GenelBakisGetirici = (
  ay: string,
  signal: AbortSignal,
) => Promise<GenelBakis>;

function abortHatasiMi(hata: unknown): boolean {
  if (typeof DOMException !== 'undefined' && hata instanceof DOMException) {
    return hata.name === 'AbortError';
  }
  return hata instanceof Error && hata.name === 'AbortError';
}

/**
 * Genel Bakış ekranında ay değişimi sırasında eski yanıtların veya iptal
 * edilmiş isteklerin güncel ayı ezmesini önleyen istek yöneticisi.
 * Her yeni yükleme önceki isteği iptal eder, önceki veriyi temizler ve
 * yalnızca en son başlatılan isteğin durum güncellemesine izin verir.
 */
export function genelBakisYukleyiciOlustur(
  getirici: GenelBakisGetirici,
  onDurumDegisti: (durum: GenelBakisDurumu) => void,
) {
  let aktifIstekId = 0;
  let aktifDenetleyici: AbortController | null = null;
  let durduruldu = false;

  async function yukle(ay: string): Promise<void> {
    if (durduruldu) return;

    aktifDenetleyici?.abort();
    aktifIstekId += 1;
    const istekId = aktifIstekId;
    const denetleyici = new AbortController();
    aktifDenetleyici = denetleyici;

    onDurumDegisti({
      ay,
      veri: null,
      yukleniyor: true,
      hata: null,
    });

    try {
      const yanit = await getirici(ay, denetleyici.signal);
      if (durduruldu || istekId !== aktifIstekId || denetleyici.signal.aborted) {
        return;
      }
      onDurumDegisti({
        ay,
        veri: yanit,
        yukleniyor: false,
        hata: null,
      });
    } catch (err: unknown) {
      if (
        durduruldu ||
        istekId !== aktifIstekId ||
        denetleyici.signal.aborted ||
        abortHatasiMi(err)
      ) {
        return;
      }
      onDurumDegisti({
        ay,
        veri: null,
        yukleniyor: false,
        hata:
          err instanceof Error && err.message
            ? err.message
            : 'Genel bakış verileri yüklenemedi.',
      });
    }
  }

  function durdur(): void {
    durduruldu = true;
    aktifIstekId += 1;
    aktifDenetleyici?.abort();
    aktifDenetleyici = null;
  }

  return {
    yukle,
    durdur,
  };
}
