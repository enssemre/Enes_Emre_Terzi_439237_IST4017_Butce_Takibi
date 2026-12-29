# IST4017 Proje 5 — Kişisel Bütçe Takibi Teslim Raporu

**Ders:** IST4017 Web Programlama (2026–2027 Güz) — Karadeniz Teknik Üniversitesi  
**Proje:** Proje 5 — Kişisel Bütçe Takibi  
**Öğrenci:** Enes Emre Terzi (439237)  
**Ekip:** Tek kişi  
**Teslim tarihi:** 29 Aralık 2026  
**GitHub deposu:** [https://github.com/enssemre/Enes_Emre_Terzi_439237_IST4017_Butce_Takibi](https://github.com/enssemre/Enes_Emre_Terzi_439237_IST4017_Butce_Takibi)

---

## 1. Giriş, Proje Kapsamı ve Roller

Kişisel Bütçe Takibi; kullanıcıların nakit, banka ve kredi hesaplarını, gelir/gider hareketlerini, gider odaklı aylık bütçelerini, CSV dışa/içe aktarımını ve aylık tekrarlayan işlem şablonlarını yönetebildiği tam yığın (full-stack) bir web uygulamasıdır.

Proje, resmi ders PDF'sine daha yakın ve sunumda kolay açıklanabilir olması için sadeleştirilmiştir: kredi kartı ekstre/limit/ödeme/faiz devri ve 30 günlük arşiv/arka plan temizlik görevi kaldırılmış; **Z1–Z8**, **O1–O10** ve beş ek puan maddesinin tamamı (**E1–E5**) korunmuştur:

| Ek Puan | Özellik | Kısa Özet |
| :--- | :--- | :--- |
| **E1** | Güvenlik sertleştirme ve profil silme | Tehdit modeli, `/auth/token` hız sınırlaması (`5/60 sn` → `429`), güvenlik başlıkları, `1 MB`/`2 MB` boyut sınırı, gizli verisiz JSON erişim günlüğü ve kullanıcı profili kalıcı silme *(uygulama yorumu)*. |
| **E2** | Docker Compose ve GitHub Actions | Nginx + FastAPI + kalıcı SQLite hacmi (`butce_verisi`), güvenilir vekil IP (`172.30.0.10`), push/PR CI iş akışı. |
| **E3** | SQL toplamaları ve DB tekillik kısıtı | Aylık kategori toplamlarının SQLAlchemy `func.sum` + `group_by` ile tek sorguda hesaplanması; `butceler` bileşik `UniqueConstraint(kullanici_id, kategori_id, ay)`. |
| **E4** | CSV dışa ve içe aktarma | FastAPI `Response` + `text/csv` (formül kaçışı); istemcide `2 MB` ön kontrolü, sütun eşleştirme, önizleme (`Aktarılabilir` / `Şüpheli Tekrar` / `Hatalı`) ve atomik `BEGIN IMMEDIATE` içe aktarma. |
| **E5** | Tekrarlayan işlemler (Onaylı + Otomatik) | Aylık gelir/gider şablonları (nakit, banka, kredi), vade bildirimi, onaylı oluşturma, `Bu Dönemi Atla`, `otomatik_olustur` modu (başlangıç + `60 sn` arka plan görevi, `24` dönem sınırı, şablon bazlı hata izolasyonu) ve DB dönem tekilliği (`409`). |

### Roller ve Gizlilik Gerekçesi

| Rol | Yetki Kapsamı | Gizlilik Gerekçesi |
| :--- | :--- | :--- |
| `kullanici` | Yalnızca kendi hesap, kategori, işlem, bütçe, CSV, tekrarlayan işlem, rapor ve profil kayıtlarını yönetir. | Kayıtta **e-posta alınmaz** (`ad`, `soyad`, `kullanici_adi`, `sifre`). Kişisel finans verileri `kullanici_id` ile izole edilir. |
| `yonetici` | Sistem varsayılan kategorilerini (`kullanici_id IS NULL`) yönetir ve kişisel ayrıntı içermeyen anonim sayısal özetleri (`/yonetim/ozet`) görüntüler. | Finansal mahremiyet gereği yöneticinin kullanıcıların hesaplarını, işlemlerini, bütçelerini veya bakiyelerini görmesi **sunucu katmanında (`403 Forbidden`) yasaklanmıştır**. |

---

## 2. Mimari Şema ve Klasör Yapısı

```mermaid
flowchart LR
    T["Tarayici (React 19 + TS + react-router)"] --> N["Nginx (port 8080 -> 80)"]
    N -->|"/ (try_files)"| SPA["Statik SPA (dist/)"]
    N -->|"/api/ (proxy_pass)"| API["FastAPI (port 8000)"]
    API --> MW["Ara Katmanlar: Govde Siniri, CORS, Guvenlik Basliklari, JSON Gunluk"]
    MW --> R["Rotalar (10 router) & Servisler"]
    R --> DB[("SQLite (/veri/butce.db - kalici hacim)")]
```

- **İstemci (`istemci/`):** React 19, TypeScript 5.7, Vite 6, `react-router` 7 ve düz CSS. Mobilde **4 sekmeli** alt gezinme çubuğu (`Özet`, `İşlemler`, `Hesaplar`, `Bütçeler`) kullanılır.
- **Sunucu (`sunucu/`):** Python 3.12, FastAPI (10 aktif router), Pydantic 2 (`KamelModel`), SQLAlchemy 2, `bcrypt`, `PyJWT`, `pydantic-settings` ve hafif E5 arka plan görevi (`app/tekrarlayan_gorev.py`).
- **Teslim düzeni:** PDF s. 34 gereği kökte `sunucu/`, `istemci/`, `docker-compose.yml`, `.env.example`, `.github/workflows/ci.yml`, `outputs/` ve `README.md` yer alır.

---

## 3. Varlık-İlişki (ER) Şeması ve Veritabanı Kısıtları

Aktif veritabanı şeması **7 ORM tablosundan** oluşur; tüm parasal alanlar kuruş cinsinden tamsayı (`INTEGER`) saklanır ve `PRAGMA foreign_keys=ON` her bağlantıda etkindir.

```mermaid
erDiagram
    KULLANICILAR ||--o{ HESAPLAR : "sahiptir (CASCADE)"
    KULLANICILAR ||--o{ KATEGORILER : "kisisel (NULL=varsayilan, CASCADE)"
    KULLANICILAR ||--o{ ISLEMLER : "yapar (CASCADE)"
    KULLANICILAR ||--o{ BUTCELER : "tanimlar (CASCADE)"
    KULLANICILAR ||--o{ TEKRARLAYAN_ISLEMLER : "olusturur (CASCADE)"
    HESAPLAR ||--o{ ISLEMLER : "kaynak/karsi (SET NULL)"
    KATEGORILER ||--o{ ISLEMLER : "etiket (SET NULL)"
    KATEGORILER ||--o{ BUTCELER : "sinir (CASCADE)"
    TEKRARLAYAN_ISLEMLER ||--o{ TEKRARLAYAN_DONEM_KAYITLARI : "donem kaydi"
    TEKRARLAYAN_ISLEMLER ||--o{ ISLEMLER : "uretilen islem"
```

### Temel Veritabanı Kısıtları ve Şema Geçişi

- **`butceler`**: `UniqueConstraint(kullanici_id, kategori_id, ay)` (`409`).
- **`islemler`**: `ux_islemler_tekrarlayan_donem` kısmi benzersiz indeksi.
- **`tekrarlayan_donem_kayitlari`**: `UniqueConstraint(tekrarlayan_islem_id, donem)` (`409`).
- **Kayıpsız SQLite geçişi (`app/sema_gecisi.py`)**: Geçiş öncesi zaman damgalı yedek alır; eski `kredi_faizi` satırlarını tutar/tarih/hesap etkisi ve rapor toplamını koruyarak `tur='gider'` (`"Kredi Faizi"`) kaydına dönüştürür; eski `kredi_odemesi` satırlarını salt-okunur korur; eski `kredi_ekstreleri` tablosunu `DROP TABLE` etmez; `tekrarlayan_islemler` tablosuna mevcut şablonları manuel (`0`) koruyacak şekilde `otomatik_olustur BOOLEAN NOT NULL DEFAULT 0` ekler.

---

## 4. Uç Nokta Tablosu ve Yetki Matrisi

| Yol | Metotlar | Yetki | Önemli Kurallar / Hata Kodları |
| :--- | :--- | :--- | :--- |
| `/` | `GET` | Herkese açık | Sağlık denetimi (`durum: "hazir"`, `surum: "1.0.0"`) |
| `/auth/kayit`, `/auth/token` | `POST` | Herkese açık | E-postasız kayıt; hız sınırlı giriş (`5/60 sn` → `429`) |
| `/profil`, `/profil/sifre`, `/profil/ilk-hesap` | `GET,PATCH,DELETE` / `PATCH` / `POST` | Giriş gerekli | `DELETE /profil` (E1 yorumu; `yonetici` → `403`) |
| `/hesaplar`, `/hesaplar/ozet`, `/{hesap_id}`, `/{hesap_id}/islemler` | `GET,POST` / `GET` / `GET,PUT,DELETE` / `GET` | `kullanici` | Ortak bakiye formülü; işlemli/şablonlu hesapta `DELETE` → `409` |
| `/kategoriler`, `/{kategori_id}` | `GET,POST` / `PUT,DELETE` | `kullanici` | Kişisel silmede işlem geçmişi korunur (`Silinmiş kategori: [ad]`) |
| `/butceler`, `/butceler/{butce_id}` | `GET,POST` / `PUT,DELETE` | `kullanici` | Sadece gider; mükerrer `409` |
| `/islemler`, `/islemler/{islem_id}` | `GET,POST` / `GET,PUT,DELETE` | `kullanici` | Filtre + sayfalama (`X-Toplam-Kayit`); eski `kredi_odemesi` kilitli `409` |
| `/raporlar/aylik-kategoriler`, `/raporlar/genel-bakis` | `GET` | `kullanici` | E3 tek SQL `func.sum` + `group_by`; ay bağımsız güncel özet |
| `/csv/disa-aktar`, `/csv/onizle`, `/csv/ice-aktar` | `GET` / `POST` / `POST` | `kullanici` | `text/csv`, `2 MB` (`413`), formül kaçışı, atomik kayıt |
| `/tekrarlayan-islemler`, `/vadesi-gelenler`, `/{id}`, `/durum`, `/onayla`, `/atla` | `GET,POST` / `GET` / `PUT,DELETE` / `PATCH` / `POST` / `POST` | `kullanici` | Nakit/banka/kredi gelir & gider; dönem tekilliği `409` |
| `/yonetim/kategoriler`, `/{id}`, `/ozet` | `GET,POST` / `PUT,DELETE` / `GET` | `yonetici` | Kullanılmış varsayılan kategoride `DELETE` → `409`; anonim sayısal özet |

---

## 5. Tasarım Kararları ve Finansal Hesaplama

1. **Kuruş Cinsinden Tamsayı Para Modeli:** Tüm tutarlar `int` (kuruş) saklanır; istemci Türkçe `12,50` biçimini kuruşa çevirir.
2. **Ortak Bakiye Formülü ve Kredi Hesapları:** `nakit`, `banka` ve `kredi` hesaplarında `guncel_bakiye = acilis_kurus + gelir - gider` kullanılır. Kredi hesabında gider borcu artırır; gelir (iade/gelir girişi) bakiyeyi artırarak borcu azaltır (banka üzerinden gerçek kredi ödemesi değildir). Eski `kredi_odemesi` satırları gider raporunda ikinci kez sayılmaz.
3. **IDOR Gizliliği (`404`) ve Yönetici İzolasyonu (`403`):** Başkasının kaydına yapılan istekler `404`, yöneticinin kişisel finans uçlarına erişimi `403` döner.
4. **Silme Korumaları ve E1 Profil Silme *(Uygulama Yorumu)*:** İşlem geçmişi/şablonu olan hesap ve kullanılmış varsayılan kategori silinemez (`409`). Kişisel kategori silindiğinde tamamlanmış işlemler `Silinmiş kategori: [ad]` ile korunur. PDF E1'deki “hesap silinince tüm verinin silinmesi” maddesi **uygulama yorumu** olarak `DELETE /profil` biçiminde uygulanmıştır.
5. **Atomik CSV Aktarımı ve Tekrarlayan Dönem Tekilliği:** CSV önizleme `2 MB` sınırlıdır; şüpheli tekrarlar kanonik anahtarla seçilemez; içe aktarma tek `BEGIN IMMEDIATE` transaction'ında çalışır. Tekrarlayan dönemler `tekrarlayan_donem_kayitlari` benzersizlik kısıtıyla korunur.

---

## 6. Numaralı Ekran Görüntüleri (İzole Demo Veritabanı — `2026-12`)

> Tüm görüntüler gerçek `sunucu/butce.db` dosyasına dokunulmadan izole sentetik demo veritabanından alınmış ve `outputs/ekran_goruntuleri/` altında saklanmıştır.

- **Şekil 1a (`sekil_01a_giris.png`):** Giriş ekranı (`/giris`).
- **Şekil 1b (`sekil_01b_kayit.png`):** E-postasız kayıt ve zorunlu ilk finans hesabı kurulum ekranı (`/kayit`).
- **Şekil 2 (`sekil_02_genel_bakis.png`):** Genel Bakış paneli (`/?ay=2026-12`) — ay seçici, vadesi gelen manuel kira, KPI özetleri ve CSS pasta grafiği (`Faturalar` `%44,1`, `Market` `%22,7`, `Saglik` `%11,2`, `Eglence` `%9,3`, `Ulasim` `%7,5`, `Kahve ve Kafe` `%5,2`).
- **Şekil 3 (`sekil_03_hesaplar.png`):** Hesaplar ekranı (`/hesaplar`) — 3 özet kutusu (`49.725,00 TL` nakit/banka, `-1.970,00 TL` kredi, `47.755,00 TL` net), sol form ve sağda 3 hesap kartı (`Cuzdan`, `Vadesiz Banka`, `Bonus Kart`).
- **Şekil 4 (`sekil_04_islemler.png`):** İşlemler ekranı (`/islemler`) — süzgeç çubuğu, tam genişlik tablo (otomatik oluşturulan `Internet Aboneligi -450,00 TL` dâhil).
- **Şekil 5a (`sekil_05a_butceler.png`):** Aylık gider bütçeleri (`/butceler?ay=2026-12`) — `Market` `%85` (turuncu), `Faturalar` `%165` (kırmızı), `Ulasim` `%46` (mavi).
- **Şekil 5b (`sekil_05b_kategoriler.png`):** Kategoriler ekranı (`/kategoriler`) — `Gider (7)` / `Gelir (4)` sekmeleri, `Varsayılan` / `Kişisel` ayrımı ve sağ form.
- **Şekil 6 (`sekil_06_profil_guvenlik.png`):** Profil ve Güvenlik ekranı (`/profil`) — profil özeti, kişisel bilgiler, şifre değiştirme ve **E1 Uygulama Yorumu** kalıcı profil silme kartı (silme düğmesi devre dışı).
- **Şekil 7a (`sekil_07a_csv_onizleme.png`):** E4 CSV içe aktarma önizlemesi (`/islemler/csv`) — `Cuzdan` hedef hesabında `Aktarılabilir: 2`, `Şüpheli Tekrar: 1` (seçilemez), `Hatalı: 1` (seçilemez).
- **Şekil 7b (`sekil_07b_tekrarlayan_islemler.png`):** E5 Tekrarlayan İşlemler (`/tekrarlayan-islemler`) — otomatik mod onay kutusu, `Onaylı` (`Aylik ev kirasi`), `Otomatik` (`Internet Aboneligi`), `Duraklatıldı` (`Spor Salonu Uyelik`) şablonları ve `Onay Bekleyenler`.
- **Şekil 8a (`sekil_08a_yonetim_paneli.png`):** Yönetici paneli (`/yonetim`) — anonim sayısal özet ve 9 varsayılan kategori yönetimi (kişisel veri yok).
- **Şekil 8b (`sekil_08b_mobil_genel_bakis.png`):** Mobil Genel Bakış (`390×844`) — yatay taşmasız görünüm ve **4 sekmeli** alt gezinme çubuğu (`Özet`, `İşlemler`, `Hesaplar`, `Bütçeler`).

---

## 7. Test ve Dağıtım Sonuçları

| Katman / Araç | Kapsam | Sonuç |
| :--- | :--- | :--- |
| Sunucu `pytest -v` | Temel şema, sadeleştirme ve `otomatik_olustur` şema geçişi, auth/oturum/profil, ortak bakiye/silme korumaları, kategori/bütçe/işlem/E3, Genel Bakış, E4 CSV, E5 onaylı+otomatik tekrarlayan (eşzamanlılık, `24` dönem, hata izolasyonu, arka plan döngüsü), E1 güvenlik/IDOR/vekil IP | **71 / 71 geçti** (`42.89 sn`, 1 Starlette deprecation uyarısı) |
| İstemci `node --test` | `oturumDeposu`, `paraFormat`, `raporYardimcilari`, `genelBakisYukleyici`, `csvYardimcilari` | **18 / 18 geçti** (`175.45 ms`) |
| TypeScript `npx tsc --noEmit` | Tüm istemci TypeScript kaynak dosyaları | **0 hata** |
| Vite `npm run build` | Üretim derlemesi (`tsc -b && vite build`, `81` modül) | **Başarılı** (`1.03 sn`, JS `380.60 kB`, CSS `24.53 kB`) |
| GitHub Actions CI (`2f1971d` — önceki Aşama 9) | Pytest, istemci test/build, Docker Compose smoke ve kalıcılık | **2f1971d commit’inde başarılı**; sonraki değişiklikler için CI sonucu bu raporda doğrulanmadı. |

---

## 8. Kaynaklar ve Yapay Zekâ (YZ) Kullanımı

### Kaynaklar
- IST4017 Web Programlama ders proje PDF'si (Bölüm 5: Proje 5 ve Bölüm 7: Genel Teslim Kuralları).
- Ders kod stili referans deposu: `tdelphi1981/IST4017-Web-Programlama-2026-2027`.
- Proje tehdit modeli: [outputs/IST4017_Proje5_Tehdit_Modeli.md](IST4017_Proje5_Tehdit_Modeli.md).

### Yapay zekâ kullanımı

| Araç | Kullanım amacı | İlgili dosyalar | Doğrulama |
| :--- | :--- | :--- | :--- |
| Antigravity | Sunucu ve istemci kodunun geliştirilmesi, Docker ve CI dosyaları, arayüz düzenlemeleri ve proje belgeleri. | `sunucu/*`, `istemci/*`, `docker-compose.yml`, `.github/workflows/ci.yml`, `outputs/*` | Test ve derleme sonuçları Bölüm 7’de. | 
| Antigravity | Proje kapsamının sadeleştirilmesi, tekrarlayan işlemlerin otomatik oluşturulması, ekran görüntüleri ve rapor düzenlemeleri. | `sunucu/app/*`, `sunucu/tests/*`, `istemci/src/*`, `istemci/tests/*`, `outputs/*` ve yapılandırma dosyaları | 71 sunucu testi ve 18 istemci testi geçti. TypeScript ve derleme kontrollerini de çalıştırdım. | 
| ChatGPT | Proje planını değerlendirmek, backend çalışma notlarını hazırlamak ve raporun dilini düzenlemek. | Proje planı, çalışma notları ve teslim raporu | Ders notları ve proje belgeleriyle karşılaştırma. |
