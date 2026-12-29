# IST4017 Proje 5 — Tehdit Modeli ve E1 Güvenlik Sertleştirme Raporu

## 1. Sistem Özeti ve Güven Sınırları

Uygulama; React 19 + TypeScript istemci (`istemci/`), FastAPI REST API (`sunucu/`) ve SQLite veritabanından oluşur.

- **Güven sınırı 1 (Tarayıcı ↔ API):** Kimliksiz istekler yalnızca `/`, `/auth/kayit` ve `/auth/token` uç noktalarına erişebilir. Diğer tüm uç noktalar `Authorization: Bearer <JWT>` doğrulamasından geçer.
- **Güven sınırı 2 (`kullanici` ↔ `yonetici`):** Standart kullanıcılar kendi finansal verilerini yönetir; yönetici yalnızca sistem varsayılan kategorilerini ve kişisel ayrıntı içermeyen anonim sayısal özetleri görebilir.
- **Güven sınırı 3 (`kullanici A` ↔ `kullanici B`):** Tüm finansal tablolar `kullanici_id` ile izole edilir; başka kullanıcıya ait kaynağa erişim bilgi sızdırmamak için okuma dâhil `404` döner.

## 2. Tehdit Kategorileri ve Alınan Önlemler

| Tehdit | Risk | Uygulanan Önlem | İlgili Kod / Test |
| :--- | :--- | :--- | :--- |
| **IDOR / Kullanıcılar arası veri sızıntısı** | Yüksek | Tüm sorgularda zorunlu `kullanici_id` filtresi; hesap, kategori, bütçe, işlem, CSV ve tekrarlayan işlem kaynaklarında başkasının kaydına `404` yanıtı. | `servisler/*.py`, `test_guvenlik_ve_idor.py` |
| **Yetkisiz erişim ve rol yükseltme** | Yüksek | Kayıtta rol sabit `"kullanici"`; kimliksiz erişime `401`, rol yetkisizliğine `403`. Yönetici hiçbir kişisel finans uç noktasına erişemez. | `bagimliliklar.py`, `rotalar/yonetim.py`, `test_guvenlik_ve_idor.py` |
| **Kaba kuvvet parola denemeleri ve bellek tüketimi** | Yüksek | `/auth/token` üzerinde IP + kullanıcı adı ve IP geneli kayan pencere hız sınırlayıcı (`5` deneme / `60 sn`), `429` + `Retry-After` başlığı. `OrderedDict` + LRU ile en fazla `10.000` anahtar tutularak bellek taşması engellenir. Parolalar `bcrypt` ile özetlenir (72 bayt sınırı doğrulanır). | `hiz_siniri.py`, `rotalar/auth.py`, `guvenlik.py` |
| **Ters vekil arkasında IP sahteciliği / ortak IP kilitleme** | Yüksek | `docker-compose.yml` özel köprü ağında (`172.30.0.0/24`) Nginx'e sabit `172.30.0.10` IP'si atanır; Uvicorn `--proxy-headers` ile **yalnızca `FORWARDED_ALLOW_IPS=172.30.0.10`** adresine güvenir (asla `*` kullanılmaz). Nginx istemcinin gönderdiği `X-Forwarded-For` / `Forwarded` başlıklarını `$remote_addr` ile ezer (`$proxy_add_x_forwarded_for` kullanılmaz). | `istemci/nginx.conf`, `sunucu/Dockerfile`, `docker-compose.yml`, `test_guvenlik_ve_idor.py` |
| **Aşırı büyük istek / DoS** | Orta | Genel isteklerde `1 MB` gövde boyutu sınırı (`GovdeBoyutuSiniriAraKatmani`, `Content-Length` ve akış kontrolüyle `413`). `/csv/onizle` için `2 MB` parça parça (`64 KB`) sınırlı dosya okuma (`_sinirli_dosya_oku`, `413`) ve en fazla `1000` satır sınırı. | `ara_katmanlar.py`, `rotalar/csv_aktarim.py` |
| **CSV formül enjeksiyonu** | Orta | CSV dışa aktarmada `=`, `+`, `-`, `@`, `\t`, `\r` ile başlayan metin hücreleri `'` önekiyle kaçırılır. | `servisler/csv_servisi.py`, `test_csv_aktarim.py` |
| **Tarayıcı, clickjacking ve MIME saldırıları** | Orta | Başarılı ve hatalı (`4xx`/`5xx`) tüm yanıtlarda `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Content-Security-Policy` ve `Permissions-Policy`. `HSTS_ETKIN=true` olduğunda `Strict-Transport-Security` eklenir. | `ara_katmanlar.py`, `ayarlar.py` |
| **Hata mesajı ve günlüklerden gizli bilgi sızıntısı** | Yüksek | Yakalanmayan hatalarda istemciye yalnızca genel Türkçe `500` yanıtı döner; yığın izi/DB ayrıntısı sızdırılmaz. Yapılandırılmış JSON erişim günlüğü (`butce.erisim`) yalnızca `zaman`, `olay`, `metot`, `yol`, `durum_kodu`, `sure_ms`, `istemci_ip` (ve `500` için `hata_sinifi`) alanlarını yazar; parola, JWT token, `Authorization`, `SECRET_KEY`, istek gövdesi ve sorgu parametreleri asla loglanmaz. | `ara_katmanlar.py`, `main.py` |
| **Gizli yapılandırma hijyeni** | Yüksek | `SECRET_KEY`, `.env`, `*.db` ve `*.db.yedek_*` dosyaları Git deposuna eklenmez; yalnızca `.env.example` izlenir. CORS origin listesi `.env` üzerinden tanımlanır (`*` kullanılmaz). | `.gitignore`, `ayarlar.py`, `main.py` |

## 3. E1 Profil Silme Uygulama Yorumu

Ders PDF’si E1 maddesindeki **“hesap silinince tüm verinin silinmesi”** ifadesi, bu projede kesin PDF yorumu olarak değil, teslim raporunda açıkça açıklanacak bir **uygulama yorumu** şeklinde **kullanıcı profilinin silinmesi (`DELETE /profil`)** olarak uygulanmıştır:

- Standart kullanıcı `DELETE /profil` çağrısıyla profilini sildiğinde kendisine bağlı tüm kişisel kayıtlar (`hesaplar`, `kategoriler`, `islemler`, `butceler`, `tekrarlayan_islemler`, `tekrarlayan_donem_kayitlari`) `CASCADE` ile anında ve kalıcı olarak silinir; eski JWT token’ı hemen geçersiz (`401`) olur.
- Diğer kullanıcıların verileri ve ortak varsayılan kategoriler (`kullanici_id IS NULL`) bu işlemden etkilenmez.
- Yönetici profili bu uç noktadan silinemez (`403`).
- Sadeleştirme sonrasında 30 günlük arşiv kaldırılmıştır; tekil finans hesabı silmede işlem veya tekrarlayan şablon bağlıysa `409` ile silme engellenir, boş hesap `204` ile silinir. Bu davranış, tüm kişisel verileri anında temizleyen `DELETE /profil` akışından ayrıdır.

## 4. Dağıtım Notları

- `HSTS_ETKIN=true` yalnızca HTTPS sonlandırılan üretim dağıtımlarında etkinleştirilmelidir.
- Sunucu `--no-access-log` ile başlatılır (`uvicorn app.main:app --no-access-log`); ayrıca `gunluklemeyi_yapilandir()` uygulama başlangıcında `uvicorn.access` günlüğünü kapatıp `butce.erisim` JSON günlükleyicisini `INFO` seviyesinde tek işleyiciyle (idempotent) yapılandırır. Böylece sorgu parametreleri varsayılan erişim günlüklerine düşmez.
- Çok süreçli (multi-worker) üretim ortamında giriş hız sınırlayıcısının paylaşımlı bir depoda (ör. Redis) tutulması önerilir; mevcut bellek içi LRU yapı tek süreçli SQLite teslim mimarisi için tasarlanmıştır.
- **Ters vekil güvenlik varsayımları:** Docker Compose düzeni Nginx'in tek kenar ters vekil olduğu varsayımına dayanır. `istemci/nginx.conf`, istemciden gelen `X-Forwarded-For`, `X-Real-IP` ve `Forwarded` başlıklarını güvenilmez kabul edip gerçek TCP bağlantı adresi (`$remote_addr`) ile ezer. `sunucu` konteyneri dış dünyaya port açmaz ve Uvicorn `--proxy-headers` yalnızca `FORWARDED_ALLOW_IPS` listesindeki sabit Nginx IP'sine (`172.30.0.10`) güvenir; asla `*` kullanılmamalıdır. İleride Nginx önüne ek bir yük dengeleyici/CDN konursa, yalnızca o vekilin IP/CIDR aralığı Nginx'te `set_real_ip_from` + `real_ip_header X-Forwarded-For;` ile açıkça tanımlanmalıdır.
