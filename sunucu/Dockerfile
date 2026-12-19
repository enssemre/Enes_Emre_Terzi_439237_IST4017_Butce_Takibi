FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /uygulama

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# Uygulama kok-disi kullanici ile calisir; kalici SQLite hacmi /veri altina baglanir.
RUN useradd --create-home --shell /usr/sbin/nologin appuser \
    && mkdir -p /veri \
    && chown -R appuser:appuser /uygulama /veri

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2)"

# Varsayilan Uvicorn erisim gunlugu sorgu parametrelerini sizdirmamak icin kapali tutulur.
# Guvenli JSON erisim gunlugunu uygulama icindeki `butce.erisim` uretir.
# `--proxy-headers` yalnizca `FORWARDED_ALLOW_IPS` ortam degiskenindeki guvenilir
# vekil IP'sinden gelen basliklara guvenir (varsayilan 127.0.0.1,::1; asla "*" degil).
# Tohum verisi otomatik yuklenmez: `docker compose exec sunucu python -m app.tohum`
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--proxy-headers"]
