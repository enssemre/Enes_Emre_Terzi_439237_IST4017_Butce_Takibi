# IST4017 Proje 5 — Kişisel Bütçe Takibi

Karadeniz Teknik Üniversitesi **IST4017 Web Programlama** dersi (2026–2027 Güz) kapsamında geliştirilen kişisel bütçe takibi, gider analizi ve finans hesabı yönetimi uygulamasıdır.

> **Mevcut Durum (Sadeleştirme Dalı — `feature/sadelestirme-pdf-uyumu`):** Proje, resmi ders PDF'sine daha yakın, sade ve savunulabilir bir kapsam için sadeleştirilmiş ve E5 otomatik tekrarlayan işlem arka plan görevi eklenmiştir. Kredi kartı ekstre/ödeme/faiz/limit sistemi ve 30 günlük arşiv/temizlik görevi kaldırılmış; `nakit`, `banka`, `kredi` hesap türleri (ortak bakiye formülüyle), tüm **Z1–Z8**, **O1–O10** ve **E1–E5** (onaylı + otomatik tekrarlayan işlemler dâhil) gereksinimleri korunmuştur. Yerel doğrulama: **71/71** `pytest`, **18/18** istemci testi, `tsc --noEmit` ve `npm run build` yeşil. **Aşama 9 (`2f1971d`)** üzerinde önceki GitHub Actions koşusu yeşildi; bu dal push edilmediği için yeni CI koşusu henüz çalışmamıştır. 12 güncel ekran görüntüsü ve 4–8 sayfalık aday PDF (`outputs/IST4017_Proje5_Teslim_Raporu_Aday.pdf`) hazırlanmıştır. **Kalan teslim adımları:** 3–5 dakikalık sesli demo kaydı, öğrenci YZ kullanım beyanı onayı, Teams ekip/tarih bilgisi ve commit/merge/push onayıdır.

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
│   ├── app/                   # ayarlar, ara_katmanlar, guvenlik, hiz_siniri, orm_modeller,
│   │                          # modeller, rotalar/, servisler/, sema_gecisi, tohum, veritabani, main
│   ├── tests/                 # pytest test paketleri (71 test)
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

`.env` içindeki `SECRET_KEY` değerini `secrets.token_urlsafe(48)` komutuyla ürettiğiniz güçlü bir metinle güncelleyin. Ardından tohum verisini yükleyip sunucuyu başlatın:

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
| `TEKRARLAYAN_KONTROL_ARALIK_SANIYE` | `60` | E5 otomatik tekrarlayan işlem arka plan kontrol aralığı (saniye). |
| `FORWARDED_ALLOW_IPS` | `172.30.0.10` | Uvicorn `--proxy-headers` için güvenilir ters vekil IP'si (Docker Compose sabit Nginx IP'si). **Asla `*` kullanmayın.** |
| `VITE_API_URL` | Yerel: `http://127.0.0.1:8000` · Docker: `/api` | Ön yüz derleme zamanı API taban adresi. |

## Demo Hesapları ve Tohum Verisi (`python -m app.tohum`)

Tohum betiği idempotenttir; her rolden örnek kullanıcı, **9 varsayılan kategori**, 4 hesap, 4 örnek işlem, 1 aylık bütçe ve 1 tekrarlayan kira şablonu oluşturur:

| Kullanıcı Adı | Rol | Şifre | Açıklama |
| :--- | :--- | :--- | :--- |
| `yonetici` | `yonetici` | `yonetici123` | Yalnızca varsayılan kategorileri yönetir ve anonim özetleri görür (kişisel işlem/bakiye göremez). |
| `ayse` | `kullanici` | `ayse1234` | `Cuzdan` (nakit), `Vadesiz Banka` (banka), `Bonus Kart` (kredi), örnek maaş/market/fatura işlemleri, `Market` bütçesi ve `Aylik ev kirasi` tekrarlayan şablonu. |
| `mehmet` | `kullanici` | `mehmet12` | İkinci standart kullanıcı (`Nakit` hesabı ve ulaşım gideri) — sahiplik ve IDOR (`404`) testleri için. |

## Ortak Bakiye Formülü ve Silme Kuralları

- Tüm hesap türlerinde (`nakit`, `banka`, `kredi`) aynı temel formül kullanılır: `guncel_bakiye = acilis_kurus + gelir - gider`.
- Kredi hesaplarında `gider` bakiyeyi düşürerek borcu artırır; `gelir` (geri ödeme/iade girişi) ortak formül kapsamında bakiyeyi artırarak borcu azaltır — bu işlem banka üzerinden gerçek kredi kartı ödemesi değildir.
- Önceki sürümlerden kalan `kredi_odemesi` satırları salt-okunur geçmiş olarak korunur ve gider raporunda ikinci kez sayılmaz; `kredi_faizi` kayıtları şema geçişinde tutar, tarih ve hesap etkisi korunarak `tur='gider'` (`"Kredi Faizi"`) kaydına dönüştürülür.
- İşlem geçmişi veya tekrarlayan işlem şablonu bağlı finans hesabı (`409`) ile işlem/bütçe/tekrarlayan şablonda kullanılmış varsayılan kategori (`409`) silinemez. Kişisel kategori silindiğinde bütçeleri ve tekrarlayan şablonları silinirken tamamlanmış işlemler `kategori_id=None` ve `Silinmiş kategori: [kategori adı]` anlık adıyla korunur.

## Ek Puan Özellikleri (E1–E5) Deneme Rehberi

### E1 — Güvenlik Sertleştirme ve Kullanıcı Profili Silme
1. **Hız sınırı (`429`):** `/auth/token` ucuna aynı kullanıcı adı/IP ile ardışık 5 yanlış şifre gönderin. 6. denemede `429 Too Many Requests` ve `Retry-After` başlığı döner.
2. **Güvenlik başlıkları ve JSON günlükleme:** `GET /` ile hatalı (`401`/`404`) yanıtlarda `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Content-Security-Policy` ve `Permissions-Policy` başlıklarını kontrol edin.
3. **IDOR ve rol sınırları:** Kimliksiz istek (`401`), `yonetici` token'ı ile `/hesaplar` veya `/islemler` (`403`), `ayse` token'ı ile `mehmet`'e ait kayda erişim (`404`) doğrulayın.
4. **Profil silme *(uygulama yorumu)*:** Yeni bir deneme kullanıcısı kaydedip Profil ekranından veya `DELETE /profil` ile profili silin. Kullanıcıya bağlı tüm kişisel veriler anında kalıcı silinir ve eski token `401` döner; diğer kullanıcıların verileri ve varsayılan kategoriler korunur.
5. Ayrıntılı tehdit modeli: [outputs/IST4017_Proje5_Tehdit_Modeli.md](outputs/IST4017_Proje5_Tehdit_Modeli.md).

### E2 — Docker Compose ve GitHub Actions CI
1. **Seçenek A** adımlarıyla `docker compose up --build -d` çalıştırın; `http://localhost:8080/islemler` adresinde `F5` yenileme yapın.
2. `docker compose exec sunucu python -m app.tohum` ile veriyi yükleyin; `ayse` ile giriş yapıp yeni bir hesap ekleyin.
3. `docker compose up -d --force-recreate --no-deps sunucu` sonrasında eklenen hesabın kalıcı SQLite hacminde (`butce_verisi`) korunduğunu doğrulayın.
4. **Ters vekil IP güvenliği:** Nginx sabit `172.30.0.10` IP'siyle çalışır ve `X-Forwarded-For` / `Forwarded` başlıklarını `$remote_addr` ile ezer; Uvicorn yalnızca `FORWARDED_ALLOW_IPS=172.30.0.10` adresine güvenir.

### E3 — SQL Toplamaları ve Bütçe Tekillik Kısıtı
1. **Bütçeler** ekranında (veya `POST /butceler` ile) aynı ay ve aynı gider kategorisi için ikinci kez bütçe eklemeyi deneyin; DB `UniqueConstraint` `(kullanici_id, kategori_id, ay)` nedeniyle `409 Conflict` döner.
2. **Genel Bakış** veya `GET /raporlar/aylik-kategoriler?ay=YYYY-AA` ucunda aylık kategori toplamları SQLAlchemy `func.sum` + `group_by` ile tek SQL sorgusunda hesaplanır.

### E4 — CSV Dışa ve İçe Aktarma
1. **İşlemler / CSV** bölümünden (veya `GET /csv/disa-aktar`) kullanıcının işlemlerini `text/csv` olarak indirin; formül enjeksiyonuna karşı `=`, `+`, `-`, `@` ile başlayan hücreler kaçırılır.
2. CSV dosyası yükleyip sütunları eşleştirin (`POST /csv/onizle`, en fazla `2 MB` ve `1000` satır). Tüm hesap türlerinde tür sütunu yoksa negatif tutar gider, pozitif tutar gelir yorumlanır; açık `Tur` sütununda iade satırları hatalı işaretlenir.
3. Şüpheli tekrarlar ve hatalı satırlar seçilemez (sunucu da reddeder). Seçilen geçerli satırlar tek `BEGIN IMMEDIATE` transaction'ında atomik kaydedilir.

### E5 — Aylık Tekrarlayan İşlemler (Onaylı ve Otomatik Mod)
1. `ayse` ile **Tekrarlayan İşlemler** ekranına gidin; tohumdan gelen `Aylik ev kirasi` şablonu **Onaylı** modda vadesi gelmiş bildirim olarak görünür.
2. Nakit, banka ve kredi hesaplarında gelir/gider şablonları desteklenir. Şablon oluştururken veya düzenlerken **"Vadesi geldiğinde işlemi otomatik oluştur"** kutusunu seçerek **Otomatik** mod açılabilir (uyarı metni geçmiş vadelerin de işlenebileceğini bildirir).
3. **Arka plan görevi (`app/tekrarlayan_gorev.py`):** Uygulama açılışında gecikmiş dönemleri bir kez kontrol eder ve çalışırken `TEKRARLAYAN_KONTROL_ARALIK_SANIYE` (varsayılan `60 sn`) aralıkla yalnızca **aktif + otomatik** şablonları işler (`durum='otomatik'`, tek turda en fazla `24` dönem, şablon bazlı hata izolasyonu).
4. **Onaylı** şablonlarda **Onayla** (`POST /tekrarlayan-islemler/{id}/onayla`) veya finansal işlem üretmeden **Bu Dönemi Atla** (`POST /tekrarlayan-islemler/{id}/atla`) akışı aynen korunur. Aynı dönem isteği ikinci kez gönderildiğinde veya otomatik işlenmiş dönem manuel onaylanmak istendiğinde DB tekillik kısıtı nedeniyle `409` döner.

## API Uç Nokta Özeti

| Grup | Uç Noktalar | Yetki / Not |
| :--- | :--- | :--- |
| Sistem & Kimlik | `GET /`, `POST /auth/kayit`, `POST /auth/token` | Kimliksiz erişim; `/auth/token` hız sınırlı (`429`) |
| Profil | `GET/PATCH/DELETE /profil`, `PATCH /profil/sifre`, `POST /profil/ilk-hesap` | Giriş gerekli; `DELETE /profil` (E1 yorumu, `yonetici` için `403`) |
| Hesaplar | `GET/POST /hesaplar`, `GET /hesaplar/ozet`, `GET/PUT/DELETE /hesaplar/{hesap_id}`, `GET /hesaplar/{hesap_id}/islemler` | Sadece `kullanici` (sahiplik: `404`; işlemli/şablonlu hesapta `DELETE` → `409`) |
| Kategoriler | `GET/POST /kategoriler`, `PUT/DELETE /kategoriler/{kategori_id}` | Sadece `kullanici` (kişisel silmede tamamlanmış işlemler korunur) |
| Bütçeler | `GET/POST /butceler`, `PUT/DELETE /butceler/{butce_id}` | Sadece `kullanici` (gider odaklı, bileşik tekillik `409`) |
| İşlemler | `GET/POST /islemler`, `GET/PUT/DELETE /islemler/{islem_id}` | Sadece `kullanici` (filtre, sayfalama `X-Toplam-Kayit`, kuruş `int`) |
| Raporlar | `GET /raporlar/aylik-kategoriler`, `GET /raporlar/genel-bakis` | Sadece `kullanici` (E3 tek SQL toplama) |
| CSV (E4) | `GET /csv/disa-aktar`, `POST /csv/onizle`, `POST /csv/ice-aktar` | Sadece `kullanici` (`text/csv`, `2 MB`, atomik kayıt) |
| Tekrarlayan (E5) | `GET/POST /tekrarlayan-islemler`, `GET /tekrarlayan-islemler/vadesi-gelenler`, `PUT/DELETE /tekrarlayan-islemler/{sablon_id}`, `PATCH /tekrarlayan-islemler/{sablon_id}/durum`, `POST /tekrarlayan-islemler/{sablon_id}/onayla`, `POST /tekrarlayan-islemler/{sablon_id}/atla` | Sadece `kullanici` (dönem tekilliği `409`) |
| Yönetim | `GET/POST /yonetim/kategoriler`, `PUT/DELETE /yonetim/kategoriler/{kategori_id}`, `GET /yonetim/ozet` | Sadece `yonetici` (kullanılmış varsayılan kategoride `DELETE` → `409`; anonim özet) |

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
- Sadeleştirme dalı (`feature/sadelestirme-pdf-uyumu`) henüz push edilmediği için yeni GitHub Actions CI koşusu çalışmamıştır.
- Güncel 12 ekran görüntüsü (`outputs/ekran_goruntuleri/`, Şekil 6 = `/profil`) ve 4–8 sayfalık aday teslim PDF'si (`outputs/IST4017_Proje5_Teslim_Raporu_Aday.pdf`) oluşturulmuştur; 3–5 dakikalık sesli demo kaydı, öğrenci YZ kullanım beyanı onayı, Teams ekip/tarih bilgisinin girilmesi ve commit/merge/push onayı beklenmektedir.
