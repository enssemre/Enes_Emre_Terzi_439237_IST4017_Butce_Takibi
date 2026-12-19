# IST4017 Proje 5 — Kişisel Bütçe Takibi

Karadeniz Teknik Üniversitesi **IST4017 Web Programlama** dersi (2026–2027 Güz) kapsamında geliştirilen kişisel bütçe takibi, gider analizi ve kredi kartı borç/ekstre yönetimi uygulamasıdır.

> **Mevcut Durum:** **Aşama 6 (Genel Bakış Panosu, Aylık Kategori Dağılım Grafiği/Tablosu, Bütçe Kullanım Çubukları ve Mobil Alt Gezinme)** tamamlanmıştır. CSV dışa/içe aktarma, tekrarlayan işlemler, güvenlik sertleştirme ve Docker/CI sıradaki aşamalarda eklenecektir.

## Teknoloji Yığını

- **Ön yüz (`istemci/`)**: React 19, TypeScript, Vite, `react-router`, düz CSS (Node.js 24 LTS, `npm`)
- **Arka uç (`sunucu/`)**: Python 3.12, FastAPI, Pydantic 2, SQLAlchemy 2 (`Mapped`, `select()`), SQLite (`BEGIN IMMEDIATE` + `PRAGMA foreign_keys=ON`)
- **Kimlik doğrulama ve ayarlar**: `bcrypt`, `PyJWT`, OAuth2 password akışı, `pydantic-settings`
- **Test**: `pytest` + FastAPI `TestClient`, `npx tsc --noEmit`, `npm run build`

## Klasör Yapısı

```text
.
├── outputs/            # Proje briefi ve güncel Proje 5 raporu
├── sunucu/             # FastAPI + SQLAlchemy 2 arka uç uygulaması ve pytest testleri
│   ├── app/
│   │   ├── ayarlar.py
│   │   ├── veritabani.py
│   │   ├── orm_modeller.py
│   │   ├── modeller.py
│   │   ├── guvenlik.py
│   │   ├── tohum.py
│   │   └── main.py
│   └── tests/
├── istemci/            # React 19 + TypeScript + Vite ön yüz uygulaması
│   └── src/
│       ├── api/
│       ├── bilesenler/
│       ├── sayfalar/
│       ├── yardimcilar/
│       └── tipler.ts
├── AGENTS.md
├── PROJE_DURUMU.md
└── README.md
```

## Kurulum ve Çalıştırma (Aşama 1)

### 1. Arka Uç (`sunucu/`)

```powershell
cd sunucu
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

`.env` içindeki `SECRET_KEY` değerini güçlü ve gizli bir metinle güncelleyin.

Tohum verisini yüklemek ve sunucuyu başlatmak için:

```powershell
python -m app.tohum
uvicorn app.main:app --reload --no-access-log
```

`--no-access-log` ile Uvicorn'un sorgu parametrelerini ham yazan varsayılan erişim günlüğü kapatılır; erişim kayıtları uygulamanın `butce.erisim` JSON günlükleyicisi tarafından gizli veri olmadan `INFO` seviyesinde üretilir.

API varsayılan olarak `http://127.0.0.1:8000` adresinde açılır (`GET /` sağlık denetimi döner).

### 2. Ön Yüz (`istemci/`)

```powershell
cd istemci
npm install
Copy-Item .env.example .env
npm run dev
```

Ön yüz varsayılan olarak `http://localhost:5173` adresinde çalışır.

## Tohum Deneme Hesapları (`python -m app.tohum`)

| Kullanıcı Adı | Rol | Şifre | Açıklama |
| :--- | :--- | :--- | :--- |
| `yonetici` | `yonetici` | `yonetici123` | Yalnızca varsayılan kategoriler ve anonim özet (Aşama 2+) |
| `ayse` | `kullanici` | `ayse1234` | Örnek nakit, banka, kredi hesabı, işlem ve bütçe verisi |
| `mehmet` | `kullanici` | `mehmet12` | İkinci kullanıcı (sahiplik ve izolasyon testleri için) |

## Uygulanan Uç Noktalar (Aşama 1–8)

- `GET /` — API sağlık denetimi
- `POST /auth/kayit` — Kayıt (`ad`, `soyad`, `kullanici_adi`, `sifre` — e-posta yok; isteğe bağlı ilk finans hesabı ile atomik kayıt)
- `POST /auth/token` — OAuth2 password akışıyla JWT üretimi
- `GET /profil`, `PATCH /profil`, `PATCH /profil/sifre`, `POST /profil/ilk-hesap` — Oturum doğrulama (sayfa yenilemede korunur), profil güncelleme, şifre değiştirme ve zorunlu ilk hesap kurulumu
- `DELETE /profil` — *(E1 uygulama yorumu)* PDF E1’deki “hesap silinince tüm verinin silinmesi” maddesinin kesin PDF gerekliliği değil, raporda açıklanacak **uygulama yorumu** olarak kullanıcı profilinin ve bağlı tüm verilerin anında kalıcı silinmesi (finans hesabı/kategori silmedeki 30 günlük arşiv politikasından ayrıdır)
- `GET/POST/PUT/DELETE /yonetim/kategoriler`, `POST /yonetim/kategoriler/{kategori_id}/geri-yukle`, `GET /yonetim/ozet` — Yalnız `yonetici` rolü; varsayılan kategorileri güvenli arşivleme/geri yükleme (`DELETE` arşivler) ve kişisel veri içermeyen anonim özetler
- `GET/POST /hesaplar`, `GET /hesaplar/ozet`, `POST /hesaplar/toplu-arsivle`, `GET/PUT/DELETE /hesaplar/{hesap_id}`, `POST /hesaplar/{hesap_id}/geri-yukle`, `GET /hesaplar/{hesap_id}/islemler` — Nakit/banka/kredi CRUD, sunucu bakiye ve eksi bakiye hesabı, tekli/toplu 30 gün arşivleme, geçmiş görüntüleme ve geri yükleme
- `GET/POST /kredi-ekstreleri`, `GET/PUT /kredi-ekstreleri/{ekstre_id}`, `POST /kredi-ekstreleri/{ekstre_id}/odeme`, `POST /kredi-ekstreleri/{ekstre_id}/faiz-uygula` — Elle dönem ekstresi girişi, nakit/banka kaynağından asgari/tam/özel ödeme (yetersiz bakiye engeli, asgari altı uyarısı, tek transaction), sonraki dönemin ilk gününe yalnızca önceki ekstrenin oranıyla devir faizi (`"Kredi Faizi"` ayrı kalem, mükerrer faiz engeli)
- `GET/POST /kategoriler`, `PUT/DELETE /kategoriler/{kategori_id}`, `POST /kategoriler/{kategori_id}/geri-yukle` — Kişisel kategori CRUD, 30 günlük arşiv/geri yükleme; süre dolduğunda arka plan görevinde (`lifespan`) bütçe/tekrarlayan şablonların silinip tamamlanmış işlemlerin `Silinmiş kategori: [kategori adı]` anlık görüntüsüyle korunması
- `GET/POST /butceler`, `PUT/DELETE /butceler/{butce_id}` — Gider odaklı aylık bütçeler, `(kullanici_id, kategori_id, ay)` bileşik tekillik kısıtı (`409`)
- `GET/POST /islemler`, `GET/PUT/DELETE /islemler/{islem_id}` — Filtreli ve sayfalı (`X-Toplam-Kayit`) gelir/gider işlemleri, Türkçe ondalık tutar girişi (`12,50`) -> kuruş dönüşümü
- `GET /raporlar/aylik-kategoriler` — *(E3)* Aylık kategori toplamlarının SQLAlchemy `func.sum` ve `group_by` ile tek SQL sorgusunda hesaplanması
- `GET /raporlar/genel-bakis` — Genel Bakış panosu için seçili ayın gelir/gider/net/kategori dağılımı/bütçe/son 5 işlemi ile güncel nakit/banka/kredi borcu özetinin birleşik sunumu (vadesi gelen tekrarlayan işlem bildirimleriyle)
- `GET /csv/disa-aktar`, `POST /csv/onizle`, `POST /csv/ice-aktar` — *(E4)* Süzgeçli `text/csv` dışa aktarma, sütun eşleştirmeli önizleme (şüpheli tekrarlar/hatalı satırlar seçilemez; kredi kartında türsüz pozitif tutar gider yorumlanır), tek veritabanı transaction'ında atomik içe aktarma
- `GET/POST /tekrarlayan-islemler`, `GET /tekrarlayan-islemler/vadesi-gelenler`, `PUT /tekrarlayan-islemler/{sablon_id}`, `PATCH /tekrarlayan-islemler/{sablon_id}/durum`, `DELETE /tekrarlayan-islemler/{sablon_id}`, `POST /tekrarlayan-islemler/{sablon_id}/onayla`, `POST /tekrarlayan-islemler/{sablon_id}/atla` — *(E5)* Aylık gelir/gider şablonları (kredi kartında yalnızca gider), en eski dönemden vade bildirimi, hedef dönem bazlı onaylama/atlama, ödeme kaynağı düzenleme ve veritabanı dönem tekilliği

## Test ve Doğrulama

```powershell
# Sunucu testleri (sunucu/ altında)
.\.venv\Scripts\pytest.exe -v

# İstemci oturum/paraFormat/raporYardimcilari/genelBakisYukleyici/csvYardimcilari testleri, tip denetimi ve üretim derlemesi (istemci/ altında)
node --test tests/oturumDeposu.test.mjs tests/paraFormat.test.mjs tests/raporYardimcilari.test.mjs tests/genelBakisYukleyici.test.mjs tests/csvYardimcilari.test.mjs
npx tsc --noEmit
npm run build
```

## Güvenlik Sertleştirme ve Tehdit Modeli (E1)

- `/auth/token` hız sınırlaması (`5` başarısız deneme / `60 sn` -> `429` + `Retry-After`, sınırlı bellek LRU).
- Tüm yanıtlarda (4xx/5xx dâhil) `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Content-Security-Policy` ve `Permissions-Policy`; HTTPS dağıtımı için `HSTS_ETKIN=true`.
- Genel `1 MB` istek gövdesi sınırı (`/csv/onizle` için `2 MB` sınırlı okuma korunur), teknik ayrıntı sızdırmayan genel `500` yanıtı ve normal başlangıçta `INFO` seviyesinde tek işleyiciyle çalışan, gizli veri içermeyen JSON erişim günlüğü (`butce.erisim`; `uvicorn.access` başlangıçta kapatılır ve başlatma komutunda `--no-access-log` kullanılır).
- Tehdit modeli ve E1 profil silme uygulama yorumu: [outputs/IST4017_Proje5_Tehdit_Modeli.md](outputs/IST4017_Proje5_Tehdit_Modeli.md).

## Bilinen Eksikler (Aşama 8 Sonrası)

- Docker Compose (`nginx` + kalıcı SQLite hacmi) ve GitHub Actions CI/CD yapılandırması ile teslim paketi Aşama 9 kapsamında eklenecektir.
- Ekip büyüklüğü ve teslim tarihi Teams duyurusu sonrasında güncellenecektir.
