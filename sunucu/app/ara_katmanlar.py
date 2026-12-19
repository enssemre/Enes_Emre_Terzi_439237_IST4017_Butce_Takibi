"""E1 güvenlik başlıkları, gövde boyutu sınırı ve gizli bilgi sızdırmayan JSON günlükleme."""

from datetime import datetime, timezone
import json
import logging
import sys
import time
from typing import Any

from fastapi import status
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.ayarlar import get_ayarlar
from app.servisler.csv_servisi import AZAMI_CSV_BOYUT_BAYT

erisim_gunlugu = logging.getLogger("butce.erisim")

# Multipart başlık/sınır payı: dosya içeriği için tam 2 MB limiti `_sinirli_dosya_oku` uygular.
CSV_MULTIPART_PAYI_BAYT = 256 * 1024
GENEL_500_MESAJI = "Sunucu tarafında beklenmeyen bir hata oluştu."
_JSON_HANDLER_ISARETI = "_butce_json_handler"


def gunluklemeyi_yapilandir() -> logging.Logger:
    """`butce.erisim` JSON günlüğünü INFO seviyesinde idempotent kurar ve `uvicorn.access`'i kapatır.

    Uvicorn'un varsayılan erişim günlüğü sorgu parametrelerini ham biçimde
    yazabildiğinden devre dışı bırakılır; erişim kayıtları yalnızca maskelenmiş
    JSON biçiminde `butce.erisim` üzerinden tek kez üretilir.
    """
    erisim_gunlugu.setLevel(logging.INFO)
    # Üst (root) günlükleyiciye bağlı işleyicilerle çift JSON kaydı oluşmasını engeller.
    erisim_gunlugu.propagate = False

    if not any(
        getattr(isleyici, _JSON_HANDLER_ISARETI, False)
        for isleyici in erisim_gunlugu.handlers
    ):
        json_isleyici = logging.StreamHandler(sys.stdout)
        json_isleyici.setLevel(logging.INFO)
        json_isleyici.setFormatter(logging.Formatter("%(message)s"))
        setattr(json_isleyici, _JSON_HANDLER_ISARETI, True)
        erisim_gunlugu.addHandler(json_isleyici)

    uvicorn_erisim = logging.getLogger("uvicorn.access")
    uvicorn_erisim.disabled = True
    uvicorn_erisim.propagate = False
    return erisim_gunlugu


def guvenlik_basliklari_olustur(hsts_etkin: bool) -> dict[str, str]:
    """Tüm API yanıtlarına uygulanacak HTTP güvenlik başlıklarını üretir."""
    basliklar = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Content-Security-Policy": (
            "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"
        ),
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    }
    if hsts_etkin:
        basliklar["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return basliklar


def _json_gunluk_yaz(kayit: dict[str, Any]) -> None:
    erisim_gunlugu.info(json.dumps(kayit, ensure_ascii=False))


class GuvenlikVeGunlukAraKatmani:
    """Güvenlik başlıklarını, genel 500 maskelemesini ve JSON erişim günlüğünü uygular.

    Günlüğe yalnızca güvenli üst veriler (`zaman`, `olay`, `metot`, `yol`,
    `durum_kodu`, `sure_ms`, `istemci_ip`) yazılır; sorgu parametreleri, istek
    gövdesi, parola, `Authorization`, JWT token veya `SECRET_KEY` asla yazılmaz.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        baslangic = time.perf_counter()
        metot = scope.get("method", "")
        yol = scope.get("path", "")
        istemci = scope.get("client")
        istemci_ip = istemci[0] if istemci else "bilinmiyor"
        guvenlik_basliklari = guvenlik_basliklari_olustur(get_ayarlar().hsts_etkin)

        durum_kodu = 500
        yanit_basladi = False
        olay = "istek"
        hata_sinifi: str | None = None

        async def _baslik_ekleyen_send(message: Message) -> None:
            nonlocal durum_kodu, yanit_basladi
            if message["type"] == "http.response.start":
                durum_kodu = int(message["status"])
                yanit_basladi = True
                mevcut_basliklar = list(message.get("headers", []))
                mevcut_adlar = {ad.lower() for ad, _ in mevcut_basliklar}
                for ad, deger in guvenlik_basliklari.items():
                    if ad.lower().encode("latin-1") not in mevcut_adlar:
                        mevcut_basliklar.append(
                            (ad.lower().encode("latin-1"), deger.encode("latin-1"))
                        )
                message = {**message, "headers": mevcut_basliklar}
            await send(message)

        try:
            await self.app(scope, receive, _baslik_ekleyen_send)
        except Exception as err:
            durum_kodu = status.HTTP_500_INTERNAL_SERVER_ERROR
            olay = "sunucu_hatasi"
            hata_sinifi = type(err).__name__
            if not yanit_basladi:
                yanit = JSONResponse(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    content={"detail": GENEL_500_MESAJI},
                    headers=guvenlik_basliklari,
                )
                await yanit(scope, receive, send)
        finally:
            sure_ms = round((time.perf_counter() - baslangic) * 1000, 2)
            kayit: dict[str, Any] = {
                "zaman": datetime.now(timezone.utc).isoformat(),
                "olay": olay,
                "metot": metot,
                "yol": yol,
                "durum_kodu": durum_kodu,
                "sure_ms": sure_ms,
                "istemci_ip": istemci_ip,
            }
            if hata_sinifi is not None:
                kayit["hata_sinifi"] = hata_sinifi
            _json_gunluk_yaz(kayit)


class GovdeBoyutuSiniriAraKatmani:
    """Genel 1 MB ve `/csv/onizle` için 2 MB + multipart payı istek gövde sınırını uygular."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    def _sinir_belirle(self, yol: str) -> int:
        if yol == "/csv/onizle":
            return AZAMI_CSV_BOYUT_BAYT + CSV_MULTIPART_PAYI_BAYT
        return get_ayarlar().govde_boyutu_limiti_bayt

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        metot = scope.get("method", "").upper()
        if metot in ("GET", "HEAD", "OPTIONS"):
            await self.app(scope, receive, send)
            return

        yol = scope.get("path", "")
        sinir = self._sinir_belirle(yol)

        for ad, deger in scope.get("headers", []):
            if ad.lower() == b"content-length":
                try:
                    uzunluk = int(deger.decode("latin-1").strip())
                except ValueError:
                    yanit = JSONResponse(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        content={"detail": "Geçersiz Content-Length başlığı."},
                    )
                    await yanit(scope, receive, send)
                    return
                if uzunluk < 0:
                    yanit = JSONResponse(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        content={"detail": "Geçersiz Content-Length başlığı."},
                    )
                    await yanit(scope, receive, send)
                    return
                if uzunluk > sinir:
                    yanit = JSONResponse(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        content={"detail": "İstek gövdesi izin verilen boyutu aşıyor."},
                    )
                    await yanit(scope, receive, send)
                    return

        parcalar: list[bytes] = []
        toplam_bayt = 0
        while True:
            mesaj = await receive()
            if mesaj["type"] == "http.disconnect":
                return
            parca = mesaj.get("body", b"")
            if parca:
                toplam_bayt += len(parca)
                if toplam_bayt > sinir:
                    yanit = JSONResponse(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        content={"detail": "İstek gövdesi izin verilen boyutu aşıyor."},
                    )
                    await yanit(scope, receive, send)
                    return
                parcalar.append(parca)
            if not mesaj.get("more_body", False):
                break

        tam_govde = b"".join(parcalar)
        govde_gonderildi = False

        async def _tekrar_receive() -> Message:
            nonlocal govde_gonderildi
            if not govde_gonderildi:
                govde_gonderildi = True
                return {
                    "type": "http.request",
                    "body": tam_govde,
                    "more_body": False,
                }
            return await receive()

        await self.app(scope, _tekrar_receive, send)
