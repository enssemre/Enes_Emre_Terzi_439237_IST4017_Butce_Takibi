# IST4017 Proje 5 — Kişisel Bütçe Takibi

Karadeniz Teknik Üniversitesi **IST4017 Web Programlama** dersi (2026–2027 Güz) kapsamında geliştirilen kişisel bütçe takibi, gider analizi ve kredi kartı borç/ekstre yönetimi uygulamasıdır.

> **Mevcut Durum (Teslim Kapanışı — Aşama 9 + Arayüz Düzenlemeleri):** Çekirdek özellikler, **E1–E5** ek puan kapsamı, Docker Compose (`nginx` + kalıcı SQLite hacmi), GitHub Actions CI iş akışı ve tüm web arayüzü düzenlemeleri tamamlanmıştır. Aşama 9 commit'i (`2f1971d`) üzerinde GitHub Actions #1 (pytest, istemci test/build, canlı Docker smoke ve kalıcılık testleri) yeşil sonuç vermiştir. Yeni arayüz düzenlemelerini içeren kapanış commit'i için GitHub Actions doğrulaması push sonrasında yapılacaktır. **Kalan teslim adımları:** numaralı ekran görüntüleri (Şekil 1–8), ekran görüntülü nihai PDF, 3–5 dakikalık sesli demo kaydı, öğrenci YZ kullanım beyanı onayı ve Teams ekip/tarih bilgisidir.

## Teknoloji Yığını ve Araç Sürümleri

- **Ön yüz (`istemci/`)**: React 19, TypeScript 5.7, Vite 6, `react-router` 7, düz CSS (**Node.js 24 LTS**, en az `>=22.0.0`, `npm`)
- **Arka uç (`sunucu/`)**: **Python 3.12**, FastAPI, Pydantic 2, SQLAlchemy 2 (`Mapped`, `select()`), SQLite (`BEGIN IMMEDIATE`, `PRAGMA foreign_keys=ON`)
- **Kimlik doğrulama ve ayarlar**: `bcrypt`, `PyJWT`, OAuth2 password akışı, `pydantic-settings`
- **Test**: `pytest` + FastAPI `TestClient`, Node.js `node --test`, `npx tsc --noEmit`, `npm run build`
- **Dağıtım ve CI (E2)**: Docker Compose v2 (`python:3.12-slim` + `node:24-alpine` / `nginx:1.27-alpine`), GitHub Actions

## Klasör Yapısı

```text
.
├── .github/workflows/ci.yml   # GitHub Actions (pytest, istemci test/build, Docker smoke + kalicilik)
├── .env.example               # Docker Compose ortam degiskenleri sablonu (gercek .env izlenmez)
├── docker-compose.yml         # FastAPI + Nginx/React + kalici SQLite hacmi (butce_verisi)
├── outputs/
│   ├── IST4017_Proje5_Teslim_Raporu.md
│   ├── IST4017_Proje5_Demo_Senaryosu.md
│   ├── IST4017_Proje5_Tehdit_Modeli.md
│   ├── IST4017_Proje5_Guncel_Proje_Raporu.md
│   └── IST4017_proje_briefi.md
├── sunucu/
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── .env.example
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── app/                   # ayarlar, ara_katmanlar, arka_plan, guvenlik, hiz_siniri, orm_modeller,
│   │                          # modeller, rotalar/, servisler/, sema_gecisi, tohum, veritabani, main
│   └── tests/                 # pytest test paketleri (79 test)
├── istemci/
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── nginx.conf
│   ├── .env.example
│   ├── src/                   # api/, bilesenler/, sayfalar/, yardimcilar/, tipler.ts
│   └── tests/                 # node --test birim testleri (18 test)
├── AGENTS.md
├── PROJE_DURUMU.md
└── README.md
```

## Kurulum ve Çalıştırma

### Seçenek A — Docker Compose ile Tek Komutla Çalıştırma (E2)

Gereksinim: **Docker Desktop** veya **Docker Engine + Docker Compose v2**.

1. Kök dizinde `.env.example` dosyasını `.env` olarak kopyalayın:

```powershell
Copy-Item .env.example .env
```

2. Güçlü bir `SECRET_KEY` üretin ve `.env` dosyasındaki `SECRET_KEY=...` satırına yazın:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

3. Servisleri derleyip başlatın (ilk açılışta otomatik tohum verisi **yüklenmez**):

```powershell
docker compose up --build -d
```

4. Demo hesapları ve örnek veriyi açıkça yükleyin (idempotenttir; birden fazla kez çalıştırmak güvenlidir):

```powershell
docker compose exec sunucu python -m app.tohum
```

5. Tarayıcıdan açın:
   - Web arayüzü: `http://localhost:8080`
   - API sağlık kontrolü (Nginx `/api/` vekili üzerinden): `http://localhost:8080/api/`
   - Derin rota yenileme (React Router SPA): `http://localhost:8080/islemler`

6. Durdurma ve temizlik:

```powershell
# Kalici SQLite hacmini koruyarak durdur
docker compose down

# Kalici SQLite veritabanini da silerek sifirla
docker compose down -v
```

> **Not (HTTP ve HSTS):** Yerel Docker geliştirme/teslim ortamında uygulama HTTP üzerinden çalıştığı için `HSTS_ETKIN=false` bırakılır. `HSTS_ETKIN=true` yalnızca HTTPS sonlandırılan bir üretim vekil sunucusu arkasında açılmalıdır.

### Seçenek B — Yerel Geliştirme Ortamı

#### 1. Arka Uç (`sunucu/`)

```powershell
cd sunucu
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

`.env` içindeki `SECRET_KEY` değerini yukarıdaki `secrets.token_urlsafe(48)` komutuyla ürettiğiniz güçlü bir metinle güncelleyin. Ardından tohum verisini yükleyip sunucuyu başlatın:

```powershell
python -m app.tohum
uvicorn app.main:app --reload --no-access-log
```

`--no-access-log` ile Uvicorn'un sorgu parametrelerini ham yazan varsayılan erişim günlüğü kapatılır; erişim kayıtları uygulamanın `butce.erisim` JSON günlükleyicisi tarafından gizli veri olmadan `INFO` seviyesinde üretilir. API varsayılan olarak `http://127.0.0.1:8000` adresinde açılır.

#### 2. Ön Yüz (`istemci/`)

```powershell
cd istemci
npm install
Copy-Item .env.example .env
npm run dev
```

Ön yüz varsayılan olarak `http://localhost:5173` adresinde açılır.

## Ortam Değişkenleri

| Değişken | Varsayılan / Örnek | Açıklama |
| :--- | :--- | :--- |
| `SECRET_KEY` | *(zorunlu, boş/örnek bırakılmaz)* | JWT imzalama anahtarı (en az 32 karakter rastgele dize). Git'e asla eklenmez. |
| `ALGORITHM` | `HS256` | JWT imzalama algoritması. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Oturum belirtecinin geçerlilik süresi (dakika). |
| `VERITABANI_URL` | Yerel: `sqlite:///butce.db` · Docker: `sqlite:////veri/butce.db` | SQLAlchemy veritabanı bağlantı adresi. |
| `CORS_ORIGINS` | Yerel: `http://localhost:5173` · Docker: `http://localhost:8080` | İzin verilen origin listesi (`*` kullanılmaz). |
| `HSTS_ETKIN` | `false` | `true` yapıldığında `Strict-Transport-Security` başlığı eklenir (yalnızca HTTPS). |
| `UYGULAMA_PORTU` | `8080` | Docker Compose Nginx dış portu. |
| `GOVDE_BOYUTU_LIMITI_BAYT` | `1000000` | Genel API istek gövdesi sınırı (`1 MB`; `/csv/onizle` `2 MB` sınırlı okur). |
| `HIZ_SINIRI_MAX_DENEME` | `5` | `/auth/token` hız sınırı penceresindeki en fazla hatalı deneme. |
| `HIZ_SINIRI_PENCERE_SANIYE` | `60` | Hız sınırı kayan pencere süresi (saniye). |
| `ARSIV_TEMIZLIK_ARALIK_SANIYE` | `300` | Süresi dolan 30 günlük kişisel arşivlerin arka plan temizlik aralığı. |
| `FORWARDED_ALLOW_IPS` | `172.30.0.10` | Uvicorn `--proxy-headers` için güvenilir ters vekil IP'si (Docker Compose sabit Nginx IP'si). **Asla `*` kullanmayın.** |
| `VITE_API_URL` | Yerel: `http://127.0.0.1:8000` · Docker: `/api` | Ön yüz derleme zamanı API taban adresi. |

## Demo Hesapları ve Tohum Verisi (`python -m app.tohum`)

Tohum betiği idempotenttir; her rolden örnek kullanıcı, 10 varsayılan kategori (`Kredi Faizi` dahil), hesaplar, örnek işlemler, bütçe ve tekrarlayan kira şablonu oluşturur:

| Kullanıcı Adı | Rol | Şifre | Açıklama |
| :--- | :--- | :--- | :--- |
| `yonetici` | `yonetici` | `yonetici123` | Yalnızca varsayılan kategorileri yönetir ve anonim özetleri görür (kişisel işlem/bakiye göremez). |
| `ayse` | `kullanici` | `ayse1234` | `Cuzdan` (nakit), `Vadesiz Banka` (banka), `Bonus Kart` (kredi), örnek maaş/market/fatura işlemleri, `Market` bütçesi ve `Aylik ev kirasi` tekrarlayan şablonu. |
| `mehmet` | `kullanici` | `mehmet12` | İkinci standart kullanıcı (`Nakit` hesabı ve ulaşım gideri) — sahiplik ve IDOR (`404`) testleri için. |

## Ek Puan Özellikleri (E1–E5) Deneme Rehberi

### E1 — Güvenlik Sertleştirme ve Kullanıcı Profili Silme
1. **Hız sınırı (`429`):** `/auth/token` ucuna aynı kullanıcı adı/IP ile ardışık 5 yanlış şifre gönderin. 6. denemede `429 Too Many Requests` ve `Retry-After` başlığı döner.
2. **Güvenlik başlıkları ve JSON günlükleme:** `GET /` (ve `GET /api/`) ile hatalı (`401`/`404`) yanıtların başlıklarında `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Content-Security-Policy` ve `Permissions-Policy` değerlerini kontrol edin. Sunucu konsolunda `butce.erisim` JSON satırlarının parola, token veya sorgu parametresi içermediğini gözlemleyin.
3. **IDOR ve rol sınırları:** Kimliksiz istek (`401`), `yonetici` token'ı ile `/hesaplar` veya `/islemler` (`403`), `ayse` token'ı ile `mehmet`'e ait bir kayda erişim (`404`) doğrulayın.
4. **Profil silme *(uygulama yorumu)*:** Yeni bir deneme kullanıcısı kaydedip Profil ekranından veya `DELETE /profil` ile profili silin. Kullanıcıya bağlı tüm kişisel veriler anında kalıcı silinir ve eski token `401` döner; diğer kullanıcıların verileri ve varsayılan kategoriler korunur. *(Bu akış, PDF E1'deki “hesap silinince tüm verinin silinmesi” maddesinin kesin PDF yorumu değil, teslim raporunda açıklanan uygulama yorumudur ve finans hesabı/kategori silmedeki 30 günlük arşivden ayrıdır.)*
5. Ayrıntılı tehdit modeli: [outputs/IST4017_Proje5_Tehdit_Modeli.md](outputs/IST4017_Proje5_Tehdit_Modeli.md).

### E2 — Docker Compose ve GitHub Actions CI
1. Yukarıdaki **Seçenek A** adımlarıyla `docker compose up --build -d` çalıştırın; `http://localhost:8080/islemler` adresinde `F5` yenileme yapın.
2. `docker compose exec sunucu python -m app.tohum` ile veriyi yükleyin; `ayse` ile giriş yapıp yeni bir hesap ekleyin.
3. `docker compose up -d --force-recreate --no-deps sunucu` ile sunucu konteyneri hacim silinmeden yeniden oluşturulduğunda eklenen hesabın kalıcı SQLite hacminde (`butce_verisi`) korunduğunu doğrulayın.
4. **Ters vekil IP güvenliği:** `docker-compose.yml` içindeki özel `butce_agi` (`172.30.0.0/24`) ağında Nginx sabit `172.30.0.10` IP'siyle çalışır; istemciden gelen sahte `X-Forwarded-For` / `Forwarded` başlıklarını `$remote_addr` ile ezer (`$proxy_add_x_forwarded_for` kullanılmaz). Uvicorn `--proxy-headers` yalnızca `FORWARDED_ALLOW_IPS=172.30.0.10` adresine güvenir (asla `*` kullanılmaz); böylece farklı kullanıcılar hız sınırında tek IP olarak görülmez ve sahte başlıklarla limit aşılamaz. Ek bir ön yük dengeleyici/CDN kullanılırsa yalnızca o vekilin IP/CIDR aralığı Nginx'te `set_real_ip_from` ile tanımlanmalıdır.
5. GitHub'a push veya pull request açıldığında `.github/workflows/ci.yml` sırasıyla `pytest -v`, 5 istemci birim testi, `tsc --noEmit`, `npm run build` (varsayılan + `VITE_API_URL=/api`), vekil IP ezme doğrulaması ve hacmi silmeden konteyner yeniden oluşturma (`--force-recreate`) kalıcılık testini çalıştırır.

### E3 — SQL Toplamaları ve Bütçe Tekillik Kısıtı
1. `ayse` ile giriş yapıp **Bütçeler** ekranında (veya `POST /butceler` ile) aynı ay ve aynı gider kategorisi için ikinci kez bütçe eklemeyi deneyin; DB `UniqueConstraint` `(kullanici_id, kategori_id, ay)` nedeniyle `409 Conflict` döner.
2. **Genel Bakış** veya `GET /raporlar/aylik-kategoriler?ay=YYYY-AA` ucunu çağırın; aylık kategori toplamları SQLAlchemy `func.sum` + `group_by` ile tek SQL sorgusunda hesaplanır.

### E4 — CSV Dışa ve İçe Aktarma
1. **İşlemler / CSV** bölümünden (veya `GET /csv/disa-aktar`) mevcut kullanıcının işlemlerini `text/csv` olarak indirin; formül enjeksiyonuna karşı `=`, `+`, `-`, `@` ile başlayan hücreler kaçırılır.
2. Örnek bir banka veya kredi kartı CSV dosyası yükleyip sütunları eşleştirin (`POST /csv/onizle`, en fazla `2 MB` ve `1000` satır; istemcide bellek öncesi `2 MB` ön kontrolü ve Nginx sınırı `3m` bulunur). Türkçe etiketler (`Nakit`, `Banka`, `Kredi Kartı`, `Gelir`, `Gider`) kullanılır.
3. Önizlemede satırların `aktarilabilir`, `supheli_tekrar` veya `hatali` olarak sınıflandırıldığını ve kredi kartında tür sütunu yoksa pozitif tutarların gider yorumlandığını kontrol edin.
4. Şüpheli tekrarlar ve hatalı satırlar seçilemez (sunucu da reddeder). Geçerli satırları seçip onayladığınızda (`POST /csv/ice-aktar`) tümü tek transaction içinde atomik kaydedilir.

### E5 — Aylık Tekrarlayan İşlemler
1. `ayse` ile **Tekrarlayan İşlemler** ekranına gidin; tohumdan gelen `Aylik ev kirasi` şablonu vadesi gelmiş bildirim olarak görünür.
2. İlgili dönem için **Onayla** (`POST /tekrarlayan-islemler/{id}/onayla`) veya finansal işlem üretmeden **Bu Dönemi Atla** (`POST /tekrarlayan-islemler/{id}/atla`) işlemini deneyin.
3. Aynı dönem isteğini ikinci kez gönderdiğinizde DB tekillik kısıtı nedeniyle `409` döner; sonraki dönem yanlışlıkla işlenmez. Ödeme kaynağını değiştirdiğinizde geçmiş işlemler etkilenmez.

## API Uç Nokta Özeti

| Grup | Uç Noktalar | Yetki / Not |
| :--- | :--- | :--- |
| Sistem & Kimlik | `GET /`, `POST /auth/kayit`, `POST /auth/token` | Kimliksiz erişim; `/auth/token` hız sınırlı (`429`) |
| Profil | `GET/PATCH/DELETE /profil`, `PATCH /profil/sifre`, `POST /profil/ilk-hesap` | Giriş gerekli; `DELETE /profil` (E1 yorumu, `yonetici` için `403`) |
| Hesaplar | `GET/POST /hesaplar`, `GET /hesaplar/ozet`, `POST /hesaplar/toplu-arsivle`, `GET/PUT/DELETE /hesaplar/{hesap_id}`, `POST /hesaplar/{hesap_id}/geri-yukle`, `GET /hesaplar/{hesap_id}/islemler` | Sadece `kullanici` (sahiplik: `404`; 30 gün arşiv) |
| Kredi Ekstreleri | `GET/POST /kredi-ekstreleri`, `GET/PUT /kredi-ekstreleri/{ekstre_id}`, `POST /kredi-ekstreleri/{ekstre_id}/odeme`, `POST /kredi-ekstreleri/{ekstre_id}/faiz-uygula` | Sadece `kullanici` (çift sayım yok, devir faizi `"Kredi Faizi"`) |
| Kategoriler | `GET/POST /kategoriler`, `PUT/DELETE /kategoriler/{kategori_id}`, `POST /kategoriler/{kategori_id}/geri-yukle`, `GET /kategoriler/{kategori_id}/bagli-kayitlar` | Sadece `kullanici` (30 gün arşiv, işlem geçmişi korunur) |
| Bütçeler | `GET/POST /butceler`, `PUT/DELETE /butceler/{butce_id}` | Sadece `kullanici` (gider odaklı, bileşik tekillik `409`) |
| İşlemler | `GET/POST /islemler`, `GET/PUT/DELETE /islemler/{islem_id}` | Sadece `kullanici` (filtre, sayfalama `X-Toplam-Kayit`, kuruş `int`) |
| Raporlar | `GET /raporlar/aylik-kategoriler`, `GET /raporlar/genel-bakis` | Sadece `kullanici` (E3 tek SQL toplama) |
| CSV (E4) | `GET /csv/disa-aktar`, `POST /csv/onizle`, `POST /csv/ice-aktar` | Sadece `kullanici` (`text/csv`, `2 MB`, atomik kayıt) |
| Tekrarlayan (E5) | `GET/POST /tekrarlayan-islemler`, `GET /tekrarlayan-islemler/vadesi-gelenler`, `PUT/DELETE /tekrarlayan-islemler/{sablon_id}`, `PATCH /tekrarlayan-islemler/{sablon_id}/durum`, `POST /tekrarlayan-islemler/{sablon_id}/onayla`, `POST /tekrarlayan-islemler/{sablon_id}/atla` | Sadece `kullanici` (dönem tekilliği `409`) |
| Yönetim | `GET/POST /yonetim/kategoriler`, `PUT/DELETE /yonetim/kategoriler/{kategori_id}`, `POST /yonetim/kategoriler/{kategori_id}/geri-yukle`, `GET /yonetim/ozet` | Sadece `yonetici` (kişisel veri erişimi yasaktır; `DELETE` arşivler) |

## Test ve Doğrulama Komutları

```powershell
# Sunucu testleri (sunucu/ altinda)
.\.venv\Scripts\python.exe -m pytest -v

# Istemci birim testleri, tip denetimi ve uretim derlemesi (istemci/ altinda)
node --test tests/oturumDeposu.test.mjs tests/paraFormat.test.mjs tests/raporYardimcilari.test.mjs tests/genelBakisYukleyici.test.mjs tests/csvYardimcilari.test.mjs
npx tsc --noEmit
npm run build
```

## Bilinen Eksikler ve Teslim Öncesi Kalan İşler

- Yerel geliştirme makinesinde Docker kurulu olmadığı için `docker compose up --build -d` canlı doğrulaması bu ortamda çalıştırılamamıştır.
- Aşama 9 commit'i (`2f1971d`) için GitHub Actions iş akışı (`.github/workflows/ci.yml`) ve canlı Docker Compose smoke/kalıcılık testleri yeşil sonuç vermiştir. Arayüz düzenlemelerini içeren yeni kapanış commit'i için GitHub Actions koşusu push sonrasında ayrıca doğrulanmalıdır.
- Teslim raporu taslağı ([outputs/IST4017_Proje5_Teslim_Raporu.md](outputs/IST4017_Proje5_Teslim_Raporu.md)) ve demo senaryosu ([outputs/IST4017_Proje5_Demo_Senaryosu.md](outputs/IST4017_Proje5_Demo_Senaryosu.md)) hazırdır; **numaralı ekran görüntüleri (Şekil 1–8)**, ekran görüntülü **nihai PDF dışa aktarımı**, **3–5 dakikalık sesli demo video kaydı** ve öğrenci YZ kullanım beyanı onayı henüz tamamlanmamıştır.
- Ekip büyüklüğü ve kesin teslim tarihi Teams duyurusuna göre güncellenecektir.
