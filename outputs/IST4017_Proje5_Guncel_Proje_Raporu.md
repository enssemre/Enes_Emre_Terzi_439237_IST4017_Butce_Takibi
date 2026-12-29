# IST4017 Proje 5 — Güncel Proje Raporu

**Proje:** Kişisel Bütçe Takibi  
**Ders:** Web Programlama (IST4017), 2026–2027 Güz  
**Rapor durumu:** Sadeleştirilmiş kapsam ve E5 otomatik tekrarlayan işlem arka plan görevi (`feature/sadelestirme-pdf-uyumu`) uygulanıp yerel testlerle doğrulanmıştır (**71/71** `pytest`, **18/18** istemci testi, `tsc --noEmit`, `npm run build`). Kredi kartı ekstre/limit/ödeme/faiz devri sistemi ve 30 günlük arşiv/temizlik görevi kaldırılarak proje resmi ders PDF'sine daha yakın ve sunumda kolay açıklanabilir hâle getirilmiştir. Yerelde Docker kurulu değildir; bu dal için GitHub Actions henüz çalışmamıştır. 12 güncel ekran görüntüsü ve aday PDF (`outputs/IST4017_Proje5_Teslim_Raporu_Aday.pdf`) hazırlanmıştır; sesli demo kaydı, Teams ekip/tarih bilgisi, öğrenci YZ kullanım beyanı onayı ve commit/merge/push onayı beklenmektedir.

## 1. Proje Özeti

Kullanıcıların nakit, banka ve kredi hesaplarını; gelir/gider hareketlerini; aylık gider bütçelerini; CSV dışa/içe aktarımını ve aylık tekrarlayan işlem şablonlarını yönettiği kişisel finans web uygulamasıdır. Her kullanıcı yalnızca kendi finansal verisini görebilir; yönetici yalnızca sistem varsayılan kategorilerini ve kişisel ayrıntı içermeyen anonim sayısal özetleri yönetir.

## 2. Kullanıcılar, Kayıt ve Profil

- Kayıtta `ad`, `soyad`, `kullanici_adi` ve `sifre` alınır; **e-posta alanı yoktur**, rol kullanıcıya seçtirilmez (`kullanici`).
- Yeni kullanıcı ilk finans hesabını oluşturma adımını atlayamaz; nakit, banka veya kredi hesabı seçebilir.
- Profil ekranından kişisel bilgiler düzenlenebilir ve şifre değiştirilebilir (UTF-8 72 bayt sınırı doğrulanır).
- Rol denetimi API tarafında yapılır: kimliksiz `401`, rol yetkisizliği `403`, başkasının kaydına erişim (IDOR) `404`.
- **E1 Uygulama Yorumu:** `DELETE /profil` standart kullanıcıya bağlı tüm verileri anında kalıcı siler (`yonetici` için `403`).

## 3. Uygulama Panelleri

- **Genel Bakış (`/`):** `+ Gelir Ekle` / `+ Gider Ekle` kısa yollarının sağında sade `?ay=YYYY-MM` ay seçici; aylık gelir, gider, dönem neti; ay seçiminden bağımsız nakit/banka toplamı, kredi toplamı ve net bakiye; CSS pasta grafiği + lejant + ayrıntılı tablo; kompakt `%80` turuncu / `%100` kırmızı bütçe çubukları; masaüstünde eşit yükseklikte kaydırmalı Son İşlemler ve Hesaplar kartları.
- **İşlemler (`/islemler`):** Kompakt tarih/hesap/kategori/tür süzgeçleri, tam genişlik tablo (mobilde kart görünümü), sayfalama (`X-Toplam-Kayit`) ve altta kompakt CSV dışa/içe aktarma kutusu. Tutarlar Türkçe ondalık (`12,50`) olarak girilir ve kuruş (`int`) saklanır.
- **Hesaplar (`/hesaplar`):** Üstte 3 özet kutusu (Nakit/Banka, Kredi, Net Bakiye); masaüstünde solda hesap ekleme/düzenleme formu, sağda hesap kartları. İşlem geçmişi veya tekrarlayan şablonu bağlı hesaplarda `Sil` devre dışıdır (`409`).
- **Bütçeler (`/butceler`):** Yalnızca gider kategorileri için aylık bütçe; aynı kullanıcı/kategori/ay için DB `UniqueConstraint` (`409`); E3 SQL `func.sum` + `group_by` kategori toplamları.
- **Kategoriler (`/kategoriler`):** `Gider` / `Gelir` sekmeli liste (`Varsayılan` / `Kişisel` ayrımı) ve sağda ekleme/düzenleme formu. Kişisel kategori silindiğinde bütçeleri ve tekrarlayan şablonları silinir; tamamlanmış işlemler `Silinmiş kategori: [kategori adı]` etiketiyle korunur. Bağlı bütçesi olan kategoride tür değişikliği `409` döner.
- **Tekrarlayan İşlemler (`/tekrarlayan-islemler`):** Üstte şablon oluşturma/düzenleme formu (`Vadesi geldiğinde işlemi otomatik oluştur` seçeneği ve geçmiş vade uyarısıyla); altta masaüstünde yan yana şablonlar (`Otomatik` / `Onaylı` rozetleriyle) ve onay bekleyen dönemler (`Onayla` / `Bu Dönemi Atla`).
- **Profil (`/profil`) ve Yönetim (`/yonetim`):** Profilde kişisel bilgiler, şifre değiştirme ve kullanıcı adı onaylı E1 kalıcı silme kartı; yönetim panelinde anonim sayısal özet ve kullanılmış kayıtlarda silme engelli (`409`) varsayılan kategori tablosu.
- **Mobil Alt Gezinme:** 4 sekme (`Özet`, `İşlemler`, `Hesaplar`, `Bütçeler`).

## 4. Ortak Bakiye Formülü ve Kredi Hesapları

- Tüm hesap türlerinde (`nakit`, `banka`, `kredi`) ortak bakiye formülü uygulanır: `guncel_bakiye = acilis_kurus + gelir - gider`.
- Kredi hesaplarında `gider` bakiyeyi düşürerek borcu artırır; `gelir` (geri ödeme/iade girişi) ortak bakiye formülü kapsamında bakiyeyi artırarak borcu azaltır (banka üzerinden gerçek kredi kartı ödemesi değildir).
- Kredi kartı ekstre oluşturma, kredi limiti (`kredi_limiti_kurus`), asgari/tam/özel ekstre ödemesi ve faiz devri sistemi kaldırılmıştır.
- Eski veritabanlarından kalan `kredi_faizi` kayıtları kayıpsız geçişte (`app/sema_gecisi.py`) tutar, tarih, hesap etkisi ve rapor toplamları korunarak `tur='gider'` (`"Kredi Faizi"`) kaydına dönüştürülür; eski `kredi_odemesi` satırları salt-okunur geçmiş olarak (`karsi_hesap_id` ile, gider toplamına eklenmeden) korunur.

## 5. Ek Puan Kapsamı (E1–E5)

| Madde | Durum | Özet |
| :--- | :--- | :--- |
| **E1** | Korundu | Tehdit modeli, `/auth/token` hız sınırı (`5/60 sn`, `429`), güvenlik başlıkları, `1 MB`/`2 MB` boyut sınırı, gizli verisiz JSON günlükleme, genel `500` maskeleme ve `DELETE /profil` (uygulama yorumu). |
| **E2** | Korundu | Docker Compose (`nginx` + sabit vekil IP `172.30.0.10` + kalıcı SQLite hacmi) ve GitHub Actions CI (`ARSIV_TEMIZLIK_ARALIK_SANIYE` kaldırıldı). |
| **E3** | Korundu | `func.sum` + `group_by` tek SQL sorgusu ve `butceler` bileşik `UniqueConstraint(kullanici_id, kategori_id, ay)`. |
| **E4** | Korundu | `text/csv` dışa aktarma (formül kaçışı, UTF-8 BOM); `2 MB` sınırlı okuma, sütun eşleştirme, kanonik tekrar kontrolü, tüm hesap türlerinde ortak işaret kuralı ve atomik `BEGIN IMMEDIATE` içe aktarma. |
| **E5** | Korundu + Geliştirildi | Nakit, banka ve kredi hesaplarında gelir/gider şablonları; **Onaylı** mod (en eski dönemden onay/atlama) ve **Otomatik** mod (`app/tekrarlayan_gorev.py`, başlangıç yakalama + `60 sn` kontrol, tur başı `24` dönem sınırı, şablon bazlı hata izolasyonu), eşzamanlı DB dönem tekilliği (`409`). |

## 6. Aktif Veri Modeli (7 ORM Tablosu)

- `kullanicilar`: `kullanici_adi`, `sifre_ozeti`, `rol`, `ad`, `soyad`.
- `hesaplar`: `kullanici_id`, `ad`, `tur`, `acilis_kurus`.
- `kategoriler`: `kullanici_id` (boşsa varsayılan), `ad`, `tur`.
- `islemler`: `kullanici_id`, `hesap_id`, `hesap_adi_anlik`, `karsi_hesap_id` (eski `kredi_odemesi` geçmişi için nullable), `kategori_id`, `kategori_adi_anlik`, `tur`, `kaynak`, `tutar_kurus`, `tarih`, `aciklama`, `tekrarlayan_islem_id`, `tekrar_donemi`.
- `butceler`: `kullanici_id`, `kategori_id`, `ay`, `sinir_kurus` (`UniqueConstraint`).
- `tekrarlayan_islemler`: `kullanici_id`, `hesap_id`, `hesap_adi_anlik`, `kategori_id`, `tutar_kurus`, `aciklama`, `siklik`, `baslangic_tarihi`, `sonraki_tarih`, `aktif_mi`, `otomatik_olustur`.
- `tekrarlayan_donem_kayitlari`: `kullanici_id`, `tekrarlayan_islem_id`, `donem`, `durum`, `islem_id` (`UniqueConstraint`).

> Not: Önceki sürümden gelen SQLite veritabanlarındaki `kredi_ekstreleri` tablosu veri kaybını önlemek için `DROP TABLE` edilmeden korunur; aktif uygulama tarafından kullanılmaz.

## 7. Teknoloji ve Teslim Gereklilikleri

- **Yığın:** React 19 + TypeScript + Vite + `react-router` + düz CSS; Python 3.12 + FastAPI + Pydantic 2 + SQLAlchemy 2 + SQLite; `bcrypt` + `PyJWT` + `pydantic-settings`; `pytest` + `node --test`.
- **Doğrulama:** **71/71** `pytest`, **18/18** `node --test`, `npx tsc --noEmit` (0 hata), `npm run build` (başarılı).
