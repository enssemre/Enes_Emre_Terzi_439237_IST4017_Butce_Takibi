# IST4017 Proje 5 — Proje Durumu ve Yol Haritası

- **Ders**: Web Programlama (IST4017), 2026–2027 Güz
- **Proje**: Proje 5 — Kişisel Bütçe Takibi
- **Birincil Kaynaklar**: Ders Proje PDF'si (Bölüm 5 & 7), [IST4017_proje_briefi.md](outputs/IST4017_proje_briefi.md), [IST4017_Proje5_Guncel_Proje_Raporu.md](outputs/IST4017_Proje5_Guncel_Proje_Raporu.md)
- **Kod Stili Referansı**: `tdelphi1981/IST4017-Web-Programlama-2026-2027`

## Netleştirilmiş ve Sadeleştirilmiş Kararlar (`feature/sadelestirme-pdf-uyumu`)
- Depo kök klasörleri PDF s. 34 gereği `sunucu/` ve `istemci/` olarak düzenlenir.
- Kayıt sırasında `ad`, `soyad`, `kullanici_adi` ve `sifre` alınır; **e-posta alanı yoktur**.
- İki rol (`kullanici` ve `yonetici`) uygulanır; yönetici yalnızca varsayılan kategorileri yönetir ve kişisel veri içermeyen anonim özetleri görür.
- Tüm parasal değerler kuruş cinsinden tamsayıdır; Türkçe ondalık (`12,50`) istemcide kuruşa çevrilir.
- **Ortak Bakiye Formülü ve Kredi Hesapları**: Kredi kartı ekstresi, kredi limiti (`kredi_limiti_kurus`), asgari/tam/özel ekstre ödemesi ve faiz devri akışı PDF'ye daha yakın, sade ve savunulabilir bir kapsam için kaldırılmıştır. `nakit`, `banka` ve `kredi` hesap türlerinin tümü korunmuş olup ortak formül (`acilis_kurus + gelir - gider`) kullanılır. Kredi hesaplarında hem `gider` (bakiyeyi düşürür/borcu artırır) hem `gelir` (bakiyeyi artırır/borcu azaltır) desteklenir. Eski veritabanlarından gelen `kredi_faizi` kayıtları geçişte `tur='gider'` (`"Kredi Faizi"`) olarak, eski `kredi_odemesi` satırları ise salt-okunur geçmiş olarak (`karsi_hesap_id` ile, gider toplamına eklenmeden) korunur.
- **30 Günlük Arşivin Kaldırılması ve Silme Korumaları**: 30 günlük hesap/kişisel kategori arşivi, geri yükleme rotaları ve arka plan temizlik görevi kaldırılmıştır. İşlem geçmişi veya tekrarlayan şablonu bulunan finans hesabı (`409`) ile işlem, bütçe veya tekrarlayan şablonda kullanılmış varsayılan kategori (`409`) silinemez; kullanılmamış kayıtlar silinebilir (`204`). Kişisel kategori silindiğinde bütçeleri ve tekrarlayan şablonları silinirken tamamlanmış işlemler tutar ve tarihleriyle korunur (`kategori_id=None`, `Silinmiş kategori: [kategori adı]`).
- **E1 Uygulama Yorumu**: PDF E1'deki “hesap silinince tüm verinin silinmesi” maddesi, kesin PDF kuralı değil teslim raporunda açıklanacak bir **uygulama yorumu** olarak kullanıcı profilinin kalıcı silinmesi (`DELETE /profil`) şeklinde ele alınır.
- **E1 Güvenlik Sertleştirme**: `/auth/token` üzerinde sınırlı bellekli (`OrderedDict` LRU, en fazla `10.000` anahtar) IP + kullanıcı adı ve IP geneli hız sınırlaması (`5` deneme / `60 sn`, `429` + `Retry-After`) uygulanır. Tüm yanıtlar (hata yanıtları dâhil) güvenlik başlıklarını taşır. Genel gövde boyutu sınırı `1 MB` (`/csv/onizle` için `2 MB`), genel `500` yakalayıcı iç ayrıntı sızdırmaz; yapılandırılmış JSON erişim günlüğü (`butce.erisim`) parola/token/sorgu parametresi yazmaz; `uvicorn.access` kapalıdır. Tehdit modeli: [IST4017_Proje5_Tehdit_Modeli.md](outputs/IST4017_Proje5_Tehdit_Modeli.md).
- **E2 Docker Compose ve CI**: Nginx + FastAPI + kalıcı SQLite hacmi (`butce_verisi`), güvenilir vekil IP (`172.30.0.10`) ve GitHub Actions iş akışı korunur (`ARSIV_TEMIZLIK_ARALIK_SANIYE` kaldırılmıştır).
- **E3 SQL Toplamaları ve Bütçe Tekilliği**: Aylık kategori toplamları SQLAlchemy `func.sum` + `group_by` ile tek sorguda hesaplanır; `butceler` tablosunda `(kullanici_id, kategori_id, ay)` bileşik `UniqueConstraint` bulunur (`409`).
- **E4 CSV Aktarımı**: Dışa aktarma FastAPI `Response` + `text/csv` (formül kaçışı ve UTF-8 BOM ile) sunar; önizleme `2 MB` sınırlı okur (`413`). Tüm hesap türlerinde ortak işaret kuralı (tür sütunu yoksa negatif → gider, pozitif → gelir) uygulanır; açık `Tur` sütununda iade satırları hatalı işaretlenir. Tekrar kontrolü kanonik anahtarla `(hesap_id, tarih, tutar_kurus, tur, normalize(aciklama))` yürütülür; içe aktarma tek `BEGIN IMMEDIATE` transaction'ında atomiktir.
- **E5 Tekrarlayan İşlemler (Onaylı + Otomatik Mod)**: Nakit, banka ve kredi hesaplarında gelir ve gider şablonları desteklenir. Mevcut **Onaylı** mod (`otomatik_olustur=False`) aynen korunur: gecikmiş dönemler en eski bekleyen dönemden başlayarak onaylanır veya `Bu Dönemi Atla` (`POST /tekrarlayan-islemler/{id}/atla`) ile işlem üretmeden atlanır. Yeni **Otomatik** modda (`otomatik_olustur=True` ve `aktif_mi=True`) `app/tekrarlayan_gorev.py` başlangıçta bir kez ve uygulama açıkken `60 sn` aralıkla (`TEKRARLAYAN_KONTROL_ARALIK_SANIYE`) vadesi gelmiş dönemleri (`durum='otomatik'`, tur başına en fazla `24` dönem, şablon bazlı hata izolasyonu) otomatik işler. Dönem tekilliği ve eşzamanlı güvenlik `BEGIN IMMEDIATE` + `uq_tekrarlayan_donem_kaydi` + `ux_islemler_tekrarlayan_donem` ile DB düzeyinde korunur (`409`). Ay sonu ve artık yıl gün koruması sürer; şablon değişiklikleri geçmiş işlemleri etkilemez.
- **Mobil Gezinme**: Sadeleştirme sonrası mobil alt menü **4 sekmelidir** (`Özet`, `İşlemler`, `Hesaplar`, `Bütçeler`).

## Geliştirme Aşamaları

| Aşama | Kapsam | Durum |
| :--- | :--- | :--- |
| **Aşama 1–9** | Çekirdek mimari, kimlik/oturum/profil, hesap/kategori/bütçe/işlem/raporlar, E1–E5, Docker Compose & CI (`2f1971d` CI yeşil) ve arayüz düzenlemeleri (`38cb044`) | **Tamamlandı** |
| **Sadeleştirme + E5 Otomatik (`feature/sadelestirme-pdf-uyumu`)** | Kredi kartı ekstre/faiz/limit, 30 gün arşiv/geri yükleme ve arşiv temizlik görevinin kaldırılması; ortak bakiye formülü, kredi hesabında gelir/gider, silme korumaları (`409`), 4 sekmeli mobil alt menü, kayıpsız SQLite şema geçişi, E5 otomatik tekrarlayan arka plan görevi, 12 güncel ekran görüntüsü ve aday PDF | **Tamamlandı (commit/merge bekleniyor)** — `71/71` pytest, `18/18` istemci testi, `tsc --noEmit` ve `npm run build` yeşil |

## Teslim Öncesi Kalan İşler
- 3–5 dakikalık sesli demo video kaydının alınması.
- Öğrenci YZ kullanım beyanı onayı (`[ÖĞRENCİ ONAYI BEKLENİYOR]`) ile Teams ekip/tarih bilgisinin girilmesi.
- Kullanıcı onayının ardından dal commit/merge/push ve yeni GitHub Actions CI koşusunun doğrulanması.
