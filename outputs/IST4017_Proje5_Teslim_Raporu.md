# IST4017 Proje 5 — Kişisel Bütçe Takibi Teslim Raporu

**Ders:** IST4017 Web Programlama (2026–2027 Güz) — Karadeniz Teknik Üniversitesi  
**Proje:** Proje 5 — Kişisel Bütçe Takibi  
**Öğrenci:** Enes Emre Terzi (439237)  
**Ekip / Teslim Tarihi:** *(Teams duyurusuna göre güncellenecek)*  
**Belge Durumu:** Teslim kapanışı taslağı — Aşama 1–9 ve tüm web arayüzü düzenlemeleri tamamlanmıştır. Aşama 9 commit'i (`2f1971d`) üzerinde GitHub Actions #1 (Docker smoke + kalıcılık dahil) yeşil sonuç vermiştir; yeni arayüz kapanış commit'i için CI koşusu push sonrasında doğrulanacaktır. Ekran görüntüleri (Şekil 1–8), nihai PDF, sesli demo kaydı, Teams ekip/tarih bilgisi ve öğrenci YZ kullanım beyanı onayı beklenmektedir.

---

## 1. Giriş, Proje Kapsamı ve Roller

Kişisel Bütçe Takibi; kullanıcıların nakit, banka ve kredi kartı hesaplarını, gelir/gider hareketlerini, gider odaklı aylık bütçelerini, kredi kartı ekstre/ödeme/faiz devrini, CSV dışa/içe aktarımını ve aylık tekrarlayan işlem şablonlarını yönetebildiği tam yığın (full-stack) bir web uygulamasıdır.

**Kapsam:** Ders PDF'sindeki tüm çekirdek gereklilikler (O1–O10), kullanıcının eklediği kredi kartı ekstre/ödeme/faiz akışı ve beş ek puan maddesinin tamamı (**E1** güvenlik sertleştirme & profil silme, **E2** Docker Compose & GitHub Actions, **E3** SQL toplamaları & DB tekillik kısıtı, **E4** CSV dışa/içe aktarma, **E5** tekrarlayan işlemler) uygulanmıştır.

### Roller ve Gizlilik Gerekçesi

| Rol | Yetki Kapsamı | Gizlilik Gerekçesi |
| :--- | :--- | :--- |
| `kullanici` | Yalnızca kendi hesap, kategori, işlem, bütçe, kredi ekstresi, CSV, tekrarlayan işlem, rapor ve profil kayıtlarını yönetir. | Kayıt sırasında **e-posta alınmaz** (`ad`, `soyad`, `kullanici_adi`, `sifre`). Kişisel finans verileri `kullanici_id` ile izole edilir. |
| `yonetici` | Sistem varsayılan kategorilerini (`kullanici_id IS NULL`) yönetir (arşivleme/geri yükleme) ve kişisel ayrıntı içermeyen anonim sayısal özetleri (`/yonetim/ozet`) görüntüler. | Finansal mahremiyet gereği yöneticinin kullanıcıların hesaplarını, işlemlerini, bütçelerini veya bakiyelerini görmesi **sunucu katmanında (`403 Forbidden`) yasaklanmıştır**. |

---

## 2. Mimari Şema ve Klasör Yapısı

```mermaid
flowchart LR
    T["Tarayici (React 19 + TS + react-router)"] --> N["Nginx (port 8080 -> 80)"]
    N -->|"/ (try_files)"| SPA["Statik SPA (dist/)"]
    N -->|"/api/ (proxy_pass)"| API["FastAPI (port 8000)"]
    API --> MW["Ara Katmanlar: Govde Siniri, CORS, Guvenlik Basliklari, JSON Gunluk"]
    MW --> R["Rotalar (11 router) & Servisler"]
    R --> DB[("SQLite (/veri/butce.db - kalici hacim)")]
    API --> BG["Arka Plan Gorevi (lifespan: 30 gun arsiv temizleyici)"]
    BG --> DB
```

- **İstemci (`istemci/`):** React 19, TypeScript 5.7, Vite 6, `react-router` 7 ve düz CSS. Çok aşamalı Docker derlemesinde `VITE_API_URL=/api` kullanılır; Nginx `/api/` önekini soyarak istekleri FastAPI'ye iletir ve React Router yollarında `try_files $uri $uri/ /index.html` ile sayfa yenilemeyi (`F5`) destekler.
- **Sunucu (`sunucu/`):** Python 3.12, FastAPI, Pydantic 2 (`KamelModel` camelCase JSON), SQLAlchemy 2 (`Mapped`, `select()`), `bcrypt`, `PyJWT` ve `pydantic-settings`. ORM modelleri (`app/orm_modeller.py`) ile Pydantic şemaları (`app/modeller.py`) ayrılmıştır.
- **Teslim düzeni:** PDF s. 34 gereği kökte `sunucu/`, `istemci/`, `docker-compose.yml`, `.env.example`, `.github/workflows/ci.yml`, `outputs/` ve `README.md` yer alır.

---

## 3. Varlık-İlişki (ER) Şeması ve Veritabanı Kısıtları

Veritabanı 8 tablodan oluşur; tüm parasal alanlar kuruş cinsinden tamsayı (`INTEGER`) saklanır ve `PRAGMA foreign_keys=ON` her bağlantıda etkindir.

```mermaid
erDiagram
    KULLANICILAR ||--o{ HESAPLAR : "sahiptir (CASCADE)"
    KULLANICILAR ||--o{ KATEGORILER : "kisisel (NULL=varsayilan, CASCADE)"
    KULLANICILAR ||--o{ ISLEMLER : "yapar (CASCADE)"
    KULLANICILAR ||--o{ BUTCELER : "tanimlar (CASCADE)"
    KULLANICILAR ||--o{ KREDI_EKSTRELERI : "izler (CASCADE)"
    KULLANICILAR ||--o{ TEKRARLAYAN_ISLEMLER : "olusturur (CASCADE)"
    HESAPLAR ||--o{ ISLEMLER : "kaynak/hedef (SET NULL odeme)"
    HESAPLAR ||--o{ KREDI_EKSTRELERI : "kart (CASCADE)"
    KATEGORILER ||--o{ ISLEMLER : "etiket (SET NULL arsiv)"
    KATEGORILER ||--o{ BUTCELER : "sinir (CASCADE)"
    TEKRARLAYAN_ISLEMLER ||--o{ TEKRARLAYAN_DONEM_KAYITLARI : "donem kaydi"
    TEKRARLAYAN_ISLEMLER ||--o{ ISLEMLER : "uretilen islem"
```

### Temel Veritabanı Kısıtları ve İndeksler

- **`butceler`**: `UniqueConstraint(kullanici_id, kategori_id, ay)` — aynı kullanıcı/kategori/ay için mükerrer bütçeyi veritabanı düzeyinde engeller (`409`).
- **`kredi_ekstreleri`**: `UniqueConstraint(kredi_hesap_id, donem)` — aynı kart ve dönem için çift ekstre oluşturulmasını engeller.
- **`islemler`**: Kısmi benzersiz indeksler `ux_islemler_tekrarlayan_donem` (tekrarlayan işlem + dönem tekilliği) ve `ux_islemler_kredi_faiz_ekstre` (aynı ekstreye ikinci faiz kaydını engelleme).
- **`tekrarlayan_donem_kayitlari`**: `UniqueConstraint(tekrarlayan_islem_id, donem)` (`uq_tekrarlayan_donem_kaydi`) — onaylanan ve atlanan dönemlerin tekrar işlenmesini engeller (`409`).
- **Tekrarlanabilir SQLite şema geçişi (`app/sema_gecisi.py`)**: Mevcut verileri koruyarak yeni sütun/indeks ve yabancı anahtar değişikliklerini `PRAGMA foreign_keys=OFF` -> tablo kurulumu -> veri kopyalama -> `PRAGMA foreign_key_check` -> `PRAGMA foreign_keys=ON` sırasıyla güvenli şekilde uygular.

---

## 4. Uç Nokta Tablosu ve Yetki Matrisi

Kimliksiz korumalı istekler **`401`**, rol yetkisizliği **`403`**, başkasının kaydına erişim (IDOR) bilgi sızdırmamak için **`404`**, çakışma/kilit/arşiv ihlali **`409`**, doğrulama hatası **`422`**, aşırı boyut **`413`** ve giriş hız sınırı aşımı **`429`** (+ `Retry-After`) döner.

| Yol | Metotlar | Yetki | Önemli Kurallar / Hata Kodları |
| :--- | :--- | :--- | :--- |
| `/` | `GET` | Herkese açık | Sağlık denetimi (`durum: "hazir"`, `surum: "1.0.0"`) |
| `/auth/kayit` | `POST` | Herkese açık | E-postasız kayıt; rol sabit `"kullanici"`; isteğe bağlı ilk hesap |
| `/auth/token` | `POST` | Herkese açık | OAuth2 password akışı; hız sınırı (`5/60 sn` -> `429`) |
| `/profil`, `/profil/sifre`, `/profil/ilk-hesap` | `GET,PATCH,DELETE` / `PATCH` / `POST` | Giriş gerekli | `DELETE /profil` (E1 yorumu; `yonetici` -> `403`) |
| `/hesaplar`, `/hesaplar/ozet`, `/hesaplar/toplu-arsivle` | `GET,POST` / `GET` / `POST` | `kullanici` | Sunucuda güncel bakiye; eksi bakiye borç gösterimi |
| `/hesaplar/{hesap_id}`, `/geri-yukle`, `/islemler` | `GET,PUT,DELETE` / `POST` / `GET` | `kullanici` | Sahiplik `404`; 30 gün arşiv ve geri yükleme |
| `/kredi-ekstreleri`, `/{ekstre_id}`, `/odeme`, `/faiz-uygula` | `GET,POST` / `GET,PUT` / `POST` / `POST` | `kullanici` | Tek transaction; fazla ödeme `422`; kilitli ekstre/çift faiz `409` |
| `/kategoriler`, `/{kategori_id}`, `/geri-yukle`, `/bagli-kayitlar` | `GET,POST` / `PUT,DELETE` / `POST` / `GET` | `kullanici` | 30 gün arşiv; bağlı bütçe varsa tür değişikliği `409` |
| `/butceler`, `/butceler/{butce_id}` | `GET,POST` / `PUT,DELETE` | `kullanici` | Sadece gider; mükerrer veya arşivli kategori `409` |
| `/islemler`, `/islemler/{islem_id}` | `GET,POST` / `GET,PUT,DELETE` | `kullanici` | Filtre + sayfalama (`X-Toplam-Kayit`); ekstre kilidi `409` |
| `/raporlar/aylik-kategoriler`, `/raporlar/genel-bakis` | `GET` | `kullanici` | E3 tek SQL `func.sum` + `group_by`; ay bağımsız güncel özet |
| `/csv/disa-aktar`, `/csv/onizle`, `/csv/ice-aktar` | `GET` / `POST` / `POST` | `kullanici` | `text/csv`, `2 MB` (`413`), formül kaçışı, atomik kayıt |
| `/tekrarlayan-islemler`, `/vadesi-gelenler`, `/{id}`, `/durum`, `/onayla`, `/atla` | `GET,POST` / `GET` / `PUT,DELETE` / `PATCH` / `POST` / `POST` | `kullanici` | Kredi kartında yalnız gider; hedef dönem tekilliği `409` |
| `/yonetim/kategoriler`, `/{id}`, `/geri-yukle`, `/ozet` | `GET,POST` / `PUT,DELETE` / `POST` / `GET` | `yonetici` | `DELETE` güvenli arşivleme yapar; anonim sayısal özet |

---

## 5. Tasarım Kararları ve Gerekçeleri

1. **Kuruş Cinsinden Tamsayı Para Modeli ve Türkçe Ondalık Girişi:** Kayan nokta (`float`) yuvarlama hatalarını önlemek için tüm parasal tutarlar sunucu ve veritabanında `int` (kuruş) olarak saklanır. İstemci Türkçe `12,50` biçimini kuruşa (`1250`) dönüştürür; hatalı veya taşan girdiler `422` ile reddedilir.
2. **IDOR Gizliliği (`404`) ve Yönetici İzolasyonu (`403`):** Başka kullanıcının kaydına yapılan okuma/yazma istekleri kaydın varlığını ifşa etmemek için `403` yerine `404` döner. `yonetici` rolünün kişisel finans rotalarına erişimi kapalıdır; böylece tekil yönetici hesabı ele geçirilse dahi kullanıcı finans verileri toplu ifşa edilemez.
3. **30 Günlük Arşiv ile E1 Profil Silme Ayrımı *(Uygulama Yorumu)*:** Finans hesabı veya kişisel kategori silindiğinde kayıt 30 gün arşivlenir (yeni işlemde kullanılamaz, geçmiş görünür, geri yüklenebilir); süre dolunca FastAPI `lifespan` arka plan görevi kişisel hesapları ve kişisel kategorileri (tamamlanmış işlemlerin `Silinmiş kategori: [kategori adı]` anlık görüntüsünü koruyarak) kalıcı temizler. Varsayılan kategoriler hiçbir zaman otomatik silinmez. Buna karşılık PDF E1'deki *"hesap silinince tüm verinin silinmesi"* maddesi, kesin PDF anlamı değil **bu raporda açıklanan bir uygulama yorumu** olarak `DELETE /profil` (kullanıcı profilinin ve bağlı tüm verilerin anında kalıcı silinmesi) biçiminde uygulanmıştır.
4. **Kredi Kartı Çift Sayımının Önlenmesi ve Dönem Faizi:** Kredi kartı harcaması gider raporunda yer alır ve borcu artırır; kredi kartı borç ödemesi ise nakit/banka bakiyesini ve kart borcunu düşürür, gider raporuna ikinci kez eklenmez. Devir faizi sonraki dönemin ilk günü (`YYYY-AA-01`) tarihli ayrı `"Kredi Faizi"` kalemi olarak yazılır ve yalnızca önceki ekstrenin kendi oranıyla bir kez hesaplanır. Ödeme kaynağı olan nakit/banka hesabı 30 gün sonra silinse bile ödeme kaydı (`hesap_id=None`, `hesap_adi_anlik`) korunur.
5. **Atomik CSV Aktarımı ve Tekrarlayan Dönem Tekilliği:** CSV önizleme `64 KB` parçalarla okunarak `2 MB` sınırını bellek taşmadan uygular; şüpheli tekrarlar kanonik anahtarla `(hesap_id, tarih, tutar_kurus, tur, normalize(aciklama))` işaretlenir ve seçilemez. İçe aktarma tek `BEGIN IMMEDIATE` transaction'ında yürütülür. Tekrarlayan işlemlerde onaylama/atlama istekleri hedef dönemi taşır ve `tekrarlayan_donem_kayitlari` benzersizlik kısıtıyla mükerrer işlenmeyi engeller.
6. **Nginx Arkasında Güvenilir Gerçek İstemci IP Yönetimi:** `docker-compose.yml` özel köprü ağında (`172.30.0.0/24`) Nginx sabit `172.30.0.10` IP'siyle çalışır ve `sunucu` dışa port açmaz. Nginx tek kenar ters vekil olarak istemcinin gönderdiği sahte `X-Forwarded-For`/`Forwarded` başlıklarını `$remote_addr` ile ezer (`$proxy_add_x_forwarded_for` kullanılmaz). Uvicorn `--proxy-headers` ile **yalnızca `FORWARDED_ALLOW_IPS=172.30.0.10`** adresine güvenir (asla `*` kullanılmaz); böylece farklı kullanıcılar hız sınırında tek IP sayılmaz ve sahte IP başlıklarıyla limit atlatılamaz. Ek bir yük dengeleyici/CDN kullanılacaksa yalnızca o vekilin IP/CIDR'ı Nginx'te `set_real_ip_from` ile tanımlanmalıdır.

---

## 6. Numaralı Ekran Görüntüleri

> **Durum:** Uygulama ekran görüntüleri henüz alınmamıştır. Nihai PDF tesliminden önce çalışan uygulamadan alınacak görüntüler aşağıdaki sırayla eklenecektir.

- **Şekil 1:** Giriş, Kayıt (e-postasız, 72 UTF-8 bayt uyumlu şifre) ve İlk Hesap Kurulumu ekranları — **[EKSİK — Uygulama çalıştırılıp ekran görüntüsü alınacak]**
- **Şekil 2:** Genel Bakış paneli (kompakt ay seçici, gelir/gider/net, ay bağımsız bakiye özeti, CSS pasta grafiği, yan lejant, kompakt `%80`/`%100` bütçe şeridi ve kaydırmalı Son İşlemler) — **[EKSİK — Uygulama çalıştırılıp ekran görüntüsü alınacak]**
- **Şekil 3:** Hesaplar ekranı (4 özet kutusu, solda form, sağda nakit/banka/kredi kartları ve 30 günlük arşiv görünümü) — **[EKSİK — Uygulama çalıştırılıp ekran görüntüsü alınacak]**
- **Şekil 4:** İşlemler ekranı (kompakt filtreler, tam genişlik tablo, sayfalama ve altta CSV dışa/içe aktarma kutusu) — **[EKSİK — Uygulama çalıştırılıp ekran görüntüsü alınacak]**
- **Şekil 5:** Bütçeler (yan yana liste/form, E3 SQL toplamları) ve Kategoriler ekranı (`Gider`/`Gelir` sekmeleri ve yanda form) — **[EKSİK — Uygulama çalıştırılıp ekran görüntüsü alınacak]**
- **Şekil 6:** Kredi Kartları ekranı (en yakın vade öne çıkan ekstre, yanında `Ödeme Yap` formu, asgari altı uyarısı ve onaylı faiz devri) — **[EKSİK — Uygulama çalıştırılıp ekran görüntüsü alınacak]**
- **Şekil 7:** CSV İçe Aktarma önizlemesi (`2 MB` ön kontrolü, Türkçe etiketler) ve Tekrarlayan İşlemler (yan yana şablonlar ve Onayla / Bu Dönemi Atla kartı) — **[EKSİK — Uygulama çalıştırılıp ekran görüntüsü alınacak]**
- **Şekil 8:** Yönetim Paneli (5 anonim özet kutusu, onaylı arşivleme), Profil (yan yana bilgi/şifre ve E1 silme kartı) ve mobil görünüm (`390×844`) — **[EKSİK — Uygulama çalıştırılıp ekran görüntüsü alınacak]**

---

## 7. Test ve Doğrulama Özeti

### Yerelde Çalıştırılan Doğrulamalar

| Katman / Araç | Kapsam | Sonuç |
| :--- | :--- | :--- |
| Sunucu `pytest -q` | Temel şema, auth/oturum/profil, hesap/arşiv, kategori/bütçe/işlem/E3, kredi ekstre/ödeme/faiz, Genel Bakış, E4 CSV, E5 tekrarlayan, E1 güvenlik/IDOR/günlükleme/vekil IP | **79 / 79 geçti** (`54.02 sn`) |
| İstemci `node --test` | `oturumDeposu`, `paraFormat`, `raporYardimcilari`, `genelBakisYukleyici`, `csvYardimcilari` | **18 / 18 geçti** |
| TypeScript `npx tsc --noEmit` | Tüm istemci TypeScript kaynak dosyaları | **0 hata** |
| Vite `npm run build` | Üretim derlemesi (`tsc -b && vite build`, `85` modül) | **Başarılı** |
| Canlı tarayıcı taraması | 13 rota masaüstü (`1280×800`) ve mobil (`390×844`; Genel Bakış ayrıca `360×800` ve `320×568`) — salt-okunur | **0 yatay taşma**, Türkçe etiketler ve onay adımları doğrulandı |
| GitHub Actions CI (`2f1971d` — Aşama 9) | Pytest, istemci test/build, Docker Compose smoke, vekil IP ezme ve `--force-recreate` SQLite kalıcılık testi | **Başarılı** *(Aşama 9 commit'i)* |

### Henüz Çalıştırılmamış Canlı Doğrulamalar ve Teslim Materyalleri

- **Yerel Docker Compose canlı testi:** *(Beklemede)* Geliştirme makinesinde Docker kurulu olmadığı için yerelde `docker compose up --build -d` çalıştırılamamıştır.
- **Yeni arayüz kapanış commit'i için GitHub Actions CI:** *(Beklemede)* Önceki CI başarısı Aşama 9 (`2f1971d`) commit'ine aittir; arayüz düzenlemelerini içeren yeni commit için CI sonucu push sonrasında doğrulanacaktır.
- **Ekran görüntüleri (Şekil 1–8) ve sesli demo kaydı:** *(Beklemede)* Nihai PDF çıktısı ve 3–5 dakikalık sesli demo video kaydı henüz hazırlanmamıştır; mevcut PDF dosyası yalnızca düzen kontrolü için **önizleme taslağıdır**.

---

## 8. Kaynaklar ve Yapay Zekâ (YZ) Kullanımı

### Kaynaklar
- IST4017 Web Programlama ders proje PDF'si (Bölüm 5: Proje 5 ve Bölüm 7: Genel Teslim Kuralları).
- Ders kod stili referans deposu: `tdelphi1981/IST4017-Web-Programlama-2026-2027`.
- Resmi dokümantasyonlar: FastAPI, SQLAlchemy 2.0, Pydantic 2, React 19, React Router 7, Nginx ve Docker Compose.
- Proje tehdit modeli: [outputs/IST4017_Proje5_Tehdit_Modeli.md](IST4017_Proje5_Tehdit_Modeli.md).

### YZ Kullanım Beyanı (PDF s. 35 Zorunlu Tablo Biçimi)

| Araç | Ne için? | Etkilenen dosyalar | Nasıl doğrulandı? |
| :--- | :--- | :--- | :--- |
| Antigravity (YZ kodlama asistanı) | Aşama 1–8 kod iskeleti, SQLAlchemy 2 modelleri, FastAPI rotaları/servisleri, React 19 arayüzü, güvenlik sertleştirme ve `pytest`/istemci testlerinin yazımında destek. | `sunucu/app/*`, `sunucu/tests/*`, `istemci/src/*`, `istemci/tests/*` | Her aşamada `pytest -v`, `node --test` (18 test), `npx tsc --noEmit`, `npm run build` ve kullanıcı onaylı inceleme adımları. |
| Antigravity (YZ kodlama asistanı) | Aşama 9 Docker/Nginx yapılandırması (güvenilir vekil IP dâhil), GitHub Actions CI iş akışı, `README.md`, teslim raporu ve demo senaryosu taslaklarının hazırlanması. | `docker-compose.yml`, `sunucu/Dockerfile`, `istemci/Dockerfile`, `istemci/nginx.conf`, `.env.example`, `.github/workflows/ci.yml`, `README.md`, `outputs/*` | Statik yapılandırma doğrulaması, backend/istemci test ve derleme koşusu; `2f1971d` commit'inde GitHub Actions canlı Docker/CI doğrulaması geçti. |
| Antigravity (YZ kodlama asistanı) | Masaüstü/mobil ortak arayüz düzenlemeleri (Genel Bakış, İşlemler, Tekrarlayan, Hesaplar, Kredi Kartları, Kategoriler, Bütçeler, Profil, Yönetim Paneli, Kayıt, CSV), taşma düzeltmeleri, onay/çift gönderim korumaları ve Türkçe etiket iyileştirmeleri. | `istemci/src/sayfalar/*`, `istemci/src/bilesenler/*`, `istemci/src/style.css`, `AGENTS.md`, `README.md`, `PROJE_DURUMU.md`, `outputs/*` | `79/79` `pytest`, `18/18` `node --test`, `npx tsc --noEmit`, `npm run build` ve 13 rotada masaüstü (`1280×800`)/mobil (`390×844`–`320×568`) salt-okunur tarayıcı kontrolü; yeni commit CI koşusu push sonrası doğrulanacak. |

#### Depoda Doğrulanabilen Kayıtlar
- `.env` ve `*.db` dosyaları `.gitignore` ile hariç tutulmuştur; depoda yalnızca `.env.example` şablonları yer alır.
- Yerel test ve derleme sonuçları Bölüm 7'de çalıştırılan gerçek çıktılara dayanmaktadır.

#### Teslim Öncesi Öğrenci Onayı Gereken Beyanlar (`[ÖĞRENCİ ONAYI BEKLENİYOR]`)
- **[ÖĞRENCİ ONAYI BEKLENİYOR]** Gerçek `.env`, `SECRET_KEY`, parolalar veya gerçek kişisel finans verilerinin hiçbir YZ aracına yapıştırılmadığı öğrenci tarafından teslim öncesi kontrol edilip onaylanacaktır.
- **[ÖĞRENCİ ONAYI BEKLENİYOR]** Depodaki her satır kod, tasarım kararı ve test sonucunun öğrenci tarafından incelendiği ve sözlü savunmada açıklanabilir olduğu öğrenci tarafından teslim öncesi onaylanacaktır.
