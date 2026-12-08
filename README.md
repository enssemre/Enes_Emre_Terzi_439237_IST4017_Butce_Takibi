# IST4017 Proje 5 — Kişisel Bütçe Takibi

Karadeniz Teknik Üniversitesi **IST4017 Web Programlama** dersi (2026–2027 Güz) kapsamında geliştirilen kişisel bütçe takibi, gider analizi ve kredi kartı borç/ekstre yönetimi uygulamasıdır.

> **Mevcut Durum:** **Aşama 3 (Finans Hesapları CRUD, Sunucu Bakiye Hesabı, Eksi Bakiye Borcu ve 30 Günlük Arşiv/Geri Yükleme/Kalıcı Temizlik)** tamamlanmıştır. Kategori, bütçe, işlem ve diğer modüller sıradaki aşamalarda eklenecektir.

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
uvicorn app.main:app --reload
```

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

## Uygulanan Uç Noktalar (Aşama 1–2)

- `GET /` — API sağlık denetimi
- `POST /auth/kayit` — Kayıt (`ad`, `soyad`, `kullanici_adi`, `sifre` — e-posta yok; isteğe bağlı ilk finans hesabı ile atomik kayıt)
- `POST /auth/token` — OAuth2 password akışıyla JWT üretimi
- `GET /profil`, `PATCH /profil`, `PATCH /profil/sifre`, `POST /profil/ilk-hesap` — Oturum doğrulama (sayfa yenilemede korunur), profil güncelleme, şifre değiştirme ve zorunlu ilk hesap kurulumu
- `DELETE /profil` — *(E1 uygulama yorumu)* PDF E1’deki “hesap silinince tüm verinin silinmesi” maddesinin kesin PDF gerekliliği değil, raporda açıklanacak **uygulama yorumu** olarak kullanıcı profilinin ve bağlı tüm verilerin anında kalıcı silinmesi (finans hesabı/kategori silmedeki 30 günlük arşiv politikasından ayrıdır)
- `GET/POST/PUT/DELETE /yonetim/kategoriler`, `GET /yonetim/ozet` — Yalnız `yonetici` rolü; varsayılan kategoriler ve kişisel veri içermeyen anonim özetler
- `GET/POST /hesaplar`, `GET /hesaplar/ozet`, `POST /hesaplar/toplu-arsivle`, `GET/PUT/DELETE /hesaplar/{hesap_id}`, `POST /hesaplar/{hesap_id}/geri-yukle`, `GET /hesaplar/{hesap_id}/islemler` — Nakit/banka/kredi CRUD, sunucu bakiye ve eksi bakiye hesabı, tekli/toplu 30 gün arşivleme, geçmiş görüntüleme ve geri yükleme

## Test ve Doğrulama

```powershell
# Sunucu testleri (sunucu/ altında)
.\.venv\Scripts\pytest.exe -v

# İstemci oturum korunması testi, tip denetimi ve üretim derlemesi (istemci/ altında)
node --test tests/oturumDeposu.test.mjs
npx tsc --noEmit
npm run build
```

## Bilinen Eksikler (Aşama 3 Sonrası)

- Kategori/bütçe/işlem rotaları, kredi ekstresi/ödeme/faiz akışı, SQL aylık raporları, CSV dışa/içe aktarma, tekrarlayan işlemler, güvenlik başlıkları/hız sınırı ve Docker/CI yapılandırması Aşama 4–9 arasında eklenecektir.
- Ekip büyüklüğü ve teslim tarihi Teams duyurusu sonrasında güncellenecektir.
