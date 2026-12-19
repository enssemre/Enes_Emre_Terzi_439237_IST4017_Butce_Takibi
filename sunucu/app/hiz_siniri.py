"""E1 giriş hız sınırlayıcı — kayan pencere ve sınırlı bellek (LRU) politikası.

`/auth/token` uç noktasında kaba kuvvet parola denemelerini sınırlamak için
istemci IP ve kullanıcı adı bazlı iki kademeli kontrol uygular. Bellek
büyümesini sınırlamak amacıyla süresi dolmuş anahtarlar temizlenir ve
`azami_anahtar` aşıldığında en eski anahtarlar LRU sırasıyla atılır.
"""

from collections import OrderedDict, deque
import math
import threading
import time

AZAMI_HIZ_SINIRI_ANAHTAR = 10_000


class GirisHizSinirlayici:
    """Sınırlı bellekli, thread-safe kayan pencere giriş hız sınırlayıcısı."""

    def __init__(self, azami_anahtar: int = AZAMI_HIZ_SINIRI_ANAHTAR) -> None:
        self._azami_anahtar = max(1, azami_anahtar)
        self._kilit = threading.Lock()
        self._kayitlar: OrderedDict[str, deque[float]] = OrderedDict()

    @property
    def anahtar_sayisi(self) -> int:
        with self._kilit:
            return len(self._kayitlar)

    def _pencere_temizle(
        self, anahtar: str, an: float, pencere_saniye: int
    ) -> deque[float] | None:
        kuyruk = self._kayitlar.get(anahtar)
        if kuyruk is None:
            return None
        sinir_zamani = an - pencere_saniye
        while kuyruk and kuyruk[0] <= sinir_zamani:
            kuyruk.popleft()
        if not kuyruk:
            del self._kayitlar[anahtar]
            return None
        self._kayitlar.move_to_end(anahtar)
        return kuyruk

    def _suresi_dolanlari_ve_tasmayi_temizle(
        self, an: float, pencere_saniye: int
    ) -> None:
        sinir_zamani = an - pencere_saniye
        silinecekler = [
            anahtar
            for anahtar, kuyruk in self._kayitlar.items()
            if not kuyruk or kuyruk[-1] <= sinir_zamani
        ]
        for anahtar in silinecekler:
            del self._kayitlar[anahtar]

        while len(self._kayitlar) > self._azami_anahtar:
            self._kayitlar.popitem(last=False)

    def _anahtarlar(self, ip: str, kullanici_adi: str) -> tuple[str, str]:
        temiz_ip = (ip or "bilinmiyor").strip()
        temiz_kullanici = (kullanici_adi or "").strip().lower()
        return (f"hesap:{temiz_ip}:{temiz_kullanici}", f"ip:{temiz_ip}")

    def kontrol_et(
        self,
        ip: str,
        kullanici_adi: str,
        *,
        max_deneme: int,
        pencere_saniye: int,
        simdi: float | None = None,
    ) -> int | None:
        """Hız sınırı aşıldıysa `Retry-After` saniyesi, değilse `None` döner."""
        an = time.monotonic() if simdi is None else simdi
        hesap_anahtar, ip_anahtar = self._anahtarlar(ip, kullanici_adi)
        ip_limiti = max(max_deneme * 4, 20)

        with self._kilit:
            bekleme_saniye = 0
            for anahtar, limit in (
                (hesap_anahtar, max_deneme),
                (ip_anahtar, ip_limiti),
            ):
                kuyruk = self._pencere_temizle(anahtar, an, pencere_saniye)
                if kuyruk is not None and len(kuyruk) >= limit:
                    kalan = pencere_saniye - (an - kuyruk[0])
                    bekleme_saniye = max(bekleme_saniye, max(1, math.ceil(kalan)))
            return bekleme_saniye if bekleme_saniye > 0 else None

    def basarisiz_kaydet(
        self,
        ip: str,
        kullanici_adi: str,
        *,
        pencere_saniye: int,
        simdi: float | None = None,
    ) -> None:
        """Başarısız giriş denemesini hesap ve IP pencerelerine kaydeder."""
        an = time.monotonic() if simdi is None else simdi
        hesap_anahtar, ip_anahtar = self._anahtarlar(ip, kullanici_adi)

        with self._kilit:
            for anahtar in (hesap_anahtar, ip_anahtar):
                kuyruk = self._pencere_temizle(anahtar, an, pencere_saniye)
                if kuyruk is None:
                    kuyruk = deque()
                    self._kayitlar[anahtar] = kuyruk
                kuyruk.append(an)
                self._kayitlar.move_to_end(anahtar)
            self._suresi_dolanlari_ve_tasmayi_temizle(an, pencere_saniye)

    def basarili_temizle(self, ip: str, kullanici_adi: str) -> None:
        """Başarılı girişte ilgili hesap+IP hata sayacını sıfırlar."""
        hesap_anahtar, _ = self._anahtarlar(ip, kullanici_adi)
        with self._kilit:
            self._kayitlar.pop(hesap_anahtar, None)

    def sifirla(self) -> None:
        """Tüm hız sınırı kayıtlarını temizler (test izolasyonu için)."""
        with self._kilit:
            self._kayitlar.clear()


giris_hiz_sinirlayici = GirisHizSinirlayici()
