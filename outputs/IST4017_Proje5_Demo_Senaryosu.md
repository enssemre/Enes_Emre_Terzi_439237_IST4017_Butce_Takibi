# IST4017 Proje 5 — 3–5 Dakikalık Sesli Demo Senaryosu

> **Durum:** **Sesli demo video kaydı henüz çekilmemiştir.** Bu belge, kayıt sırasında izlenecek zaman damgalı senaryodur.  
> **Hedef süre:** `04:30` (PDF zorunlu aralık: 3–5 dakika)  
> **Hazırlık:** Tohum verisi yüklenmiş (`python -m app.tohum` veya `docker compose exec sunucu python -m app.tohum`), tarayıcıda temiz oturum ve ikinci bir terminalde `pytest` komutu hazır tutulur.

---

## `00:00 – 00:35` · Tanıtım ve Mimari

- **Ekran:** `README.md` / proje klasör yapısı (`sunucu/`, `istemci/`, `docker-compose.yml`) ve ardından uygulamanın giriş sayfası.
- **Konuşma:**
  - IST4017 Proje 5 — Kişisel Bütçe Takibi uygulamasını tanıt.
  - Yığın: React 19 + TypeScript + `react-router` (istemci), FastAPI + SQLAlchemy 2 + SQLite (sunucu), `bcrypt` + `PyJWT` kimlik doğrulama ve E2 Docker Compose (`nginx` + kalıcı SQLite hacmi) / GitHub Actions CI.
  - İki rol (`kullanici` ve `yonetici`); yöneticinin finansal mahremiyet gereği kişisel işlem/bakiye göremediğini kısaca vurgula.

## `00:35 – 01:20` · Kayıt, Giriş, Oturumun Korunması ve Çıkış

- **Ekran:** Kayıt ve giriş ekranları, ardından Genel Bakış sayfası.
- **Adımlar:**
  1. Kayıt formunu göster: e-posta alanı yoktur (`ad`, `soyad`, `kullanici_adi`, `sifre`); rol kullanıcıya seçtirilmez.
  2. `ayse` / `ayse1234` ile giriş yap.
  3. **Sayfa yenileme (`F5`) yap** — oturumun ve kullanıcı bilgisinin korunduğunu göster.
  4. Çıkış yapıp tekrar `ayse` ile giriş yap.
- **Konuşma:** JWT doğrulamasının her sayfa yenilemesinde `GET /profil` üzerinden tazelendiğini ve çıkışta oturumun temizlendiğini belirt.

## `01:20 – 02:45` · Çekirdek ve E3–E5 Uçtan Uca Akış

- **Ekran:** Hesaplar → İşlemler → Bütçeler & Genel Bakış → Kredi Ekstreleri → CSV & Tekrarlayan İşlemler.
- **Adımlar:**
  1. **Hesaplar:** `Cuzdan` (nakit), `Vadesiz Banka` (banka), `Bonus Kart` (kredi) kartlarını, güncel sunucu bakiyesini ve eksi bakiye borç / 30 günlük arşiv bilgisini göster.
  2. **İşlemler:** Türkçe ondalık tutar (`12,50`) ile yeni bir gider işlemi ekle; filtre ve sayfalama (`X-Toplam-Kayit`) ile kaydın listede göründüğünü göster.
  3. **Genel Bakış & Bütçeler (E3):** Ay seçiciyi değiştir; nakit/banka/kredi borcu ve net bakiye özetinin ay seçiminden bağımsız olduğunu, kategori grafiği ve `%80` turuncu / `%100` kırmızı bütçe çubuklarını göster.
  4. **Kredi Ekstreleri:** Kredi kartı harcamasının borcu artırdığını, nakit/banka ödemesinin gider raporunda **çift sayılmadığını**, devir faizinin ayrı `"Kredi Faizi"` kalemi olarak eklendiğini anlat.
  5. **CSV (E4) & Tekrarlayan (E5):** `GET /csv/disa-aktar` ile dışa aktarmayı ve banka ekstresi CSV önizlemesini (şüpheli tekrar/hatalı satırların seçilememesi) göster; vadesi gelen `Aylik ev kirasi` şablonunda **Onayla** veya **Bu Dönemi Atla** akışını göster.

## `02:45 – 03:30` · Yetki, Rol ve IDOR Denemesi (`401` / `403` / `404`)

- **Ekran:** Tarayıcı Geliştirici Araçları / Swagger veya `curl`/PowerShell terminal.
- **Adımlar:**
  1. **Kimliksiz (`401`):** Token olmadan `GET /hesaplar` çağrısı -> `401 Unauthorized`.
  2. **Rol yetkisizliği (`403`):** `yonetici` (`yonetici123`) ile giriş yapıp Yönetim Paneli'nde yalnızca varsayılan kategorileri ve anonim özeti göster; aynı token ile `GET /hesaplar` veya `GET /islemler` çağrısında **`403 Forbidden`** döndüğünü göster.
  3. **IDOR (`404`):** `ayse` token'ı ile `mehmet`'e ait bir hesap/işlem ID'sine erişim denemesi -> varlığı gizleyen **`404 Not Found`**.

## `03:30 – 04:00` · Hata ve Güvenlik Durumları (`409` / `422` / `429`)

- **Ekran:** Arayüz ve/veya terminal.
- **Adımlar:**
  1. **Çakışma (`409`):** `ayse` için aynı ay ve aynı gider kategorisine ikinci bütçe eklemeyi dene -> DB `UniqueConstraint` nedeniyle **`409 Conflict`**.
  2. **Doğrulama (`422`):** Hatalı tutar veya kalan ekstre borcunu aşan özel kredi ödemesi gönder -> **`422 Unprocessable Entity`**.
  3. **Hız sınırı (`429` — E1):** Yanlış şifreyle 6 ardışık `/auth/token` denemesi yap -> **`429 Too Many Requests`** ve `Retry-After` başlığı.
  4. Kısaca yanıt başlıklarındaki `X-Content-Type-Options: nosniff` ve `X-Frame-Options: DENY` değerlerini ve `DELETE /profil` (E1 uygulama yorumu) ayrımını an.

## `04:00 – 04:30` · Test Çıktısı ve Kapanış

- **Ekran:** Terminal.
- **Adımlar:**
  1. `sunucu/` altında `.\.venv\Scripts\python.exe -m pytest -v` çıktısını (**79 passed**) göster.
  2. `istemci/` altında `node --test ...` (**18 passed**), `npx tsc --noEmit` ve `npm run build` özetini göster.
- **Konuşma:** E2 Docker Compose ve GitHub Actions CI akışını özetle; dinlediği için teşekkür edip demoyu bitir.

---

### Kayıt Öncesi Kontrol Listesi
- [ ] Mikrofon ses seviyesi ve ekran çözünürlüğü (`1080p`) kontrol edildi.
- [ ] Ekranda `.env`, `SECRET_KEY` veya gerçek kişisel bilgi görünmüyor.
- [ ] Süre 3:00–5:00 dakika aralığında.
- [ ] Video dosyası / bağlantısı teslim paketine eklendi.
