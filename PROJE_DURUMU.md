# IST4017 Proje 5 — Proje Durumu ve Yol Haritası

- **Ders**: Web Programlama (IST4017), 2026–2027 Güz
- **Proje**: Proje 5 — Kişisel Bütçe Takibi
- **Birincil Kaynaklar**: Ders Proje PDF'si (Bölüm 5 & 7), [IST4017_proje_briefi.md](outputs/IST4017_proje_briefi.md), [IST4017_Proje5_Guncel_Proje_Raporu.md](outputs/IST4017_Proje5_Guncel_Proje_Raporu.md)
- **Kod Stili Referansı**: `tdelphi1981/IST4017-Web-Programlama-2026-2027`

## Netleştirilmiş Kararlar
- Depo kök klasörleri PDF s. 34 gereği `sunucu/` ve `istemci/` olarak düzenlenir.
- Kayıt sırasında `ad`, `soyad`, `kullanici_adi` ve `sifre` alınır; **e-posta alanı yoktur**.
- En az iki rol (`kullanici` ve `yonetici`) uygulanır; yönetici yalnızca varsayılan kategorileri yönetir ve kişisel veri içermeyen anonim özetleri görür.
- Tüm parasal değerler kuruş cinsinden tamsayıdır; Türkçe ondalık (`12,50`) istemcide kuruşa çevrilir.
- Kredi kartı harcamaları kategoriye bağlı gider olup kart borcunu artırır; kredi ödemesi gider raporunda ikinci kez sayılmaz. Dönem devir faizi, sonraki dönemin ilk günü (`YYYY-AA-01`) tarihli ve yalnızca önceki ekstrenin kendi aylık faiz oranıyla hesaplanarak aylık gider raporunda ayrı `"Kredi Faizi"` kalemi olur ve toplam gidere yalnızca bir kez eklenir; faiz uygulanmış ekstrelerde finansal tutar/oran kilitlenir ve devreden eski ekstreye yeni ödeme kapatılır; kredi ödemeleri tek `BEGIN IMMEDIATE` veritabanı transaction'ında yürütülür. Ödeme kaynağı olan nakit/banka hesabı 30 gün sonunda kalıcı silinse bile kredi ödemesi kaydı (`hesap_id=None`, `hesap_adi_anlik`) ve borç indirimi korunur; ekstre borcu kartın güncel toplam borcunu aşamaz ve kronolojik sıraya aykırı geçmiş döneme ekstre eklenemez.
- **Yönetici varsayılan kategorileri**: Arşivleme zamanı kaydedilir ancak otomatik kalıcı silme yapılmaz; yönetici tarafından açıkça geri yüklenebilir (`POST /yonetim/kategoriler/{id}/geri-yukle`). Arşivli varsayılan kategori yeni kayıtlarda kullanılamaz (`409`), aynı ad ve türde yeni kategori eklemek otomatik geri yükleme yapmaz (`409`); geçmiş kayıtlar görünür kalır.
- Finans hesabı silindiğinde 30 gün arşivlenir (30 gün içinde geri yüklenebilir, arşivliyken yeni işlem yapılamaz, geçmiş görünür), süre sonunda ilişkili verilerle arka plan temizlik döngüsünde (`lifespan`) kalıcı silinir.
- Kişisel kategori silindiğinde 30 gün arşivlenir (geri yüklenebilir, yeni işlemlerde seçilemez; mevcut bütçe/tekrarlayan şablonlar yalnızca görüntülenir), 30 gün dolunca arka plan temizliğinde kategori, bağlı bütçeler ve tekrarlayan işlem şablonları silinirken tamamlanmış işlemler tutar ve tarihleriyle korunur (`kategori_id=None`, `Silinmiş kategori: [kategori adı]`).
- **E1 Uygulama Yorumu**: PDF E1'deki “hesap silinince tüm verinin silinmesi” maddesi, kesin PDF kuralı değil teslim raporunda açıklanacak bir **uygulama yorumu** olarak kullanıcı profilinin kalıcı silinmesi şeklinde ele alınır ve 30 günlük finans hesabı/kategori arşivinden ayrı tutulur.
- Oturum açıldıktan sonra sayfa yenilendiğinde oturumun korunması **Aşama 2** kapsamına, tamamlanma ölçütüne ve testlerine dâhildir.
- Beş ek puan özelliği (E1–E5) kapsam dâhilindedir.
- **E4 CSV Aktarımı**: Dışa aktarma FastAPI `Response` + `text/csv` (formül kaçışı ve UTF-8 BOM ile) sunar; önizleme yüklemeleri tüm dosyayı belleğe almadan 64 KB parçalarla okunur ve 2 MB sınırı aşılırsa `413` döner. Önizleme satırları `aktarilabilir`, `supheli_tekrar` veya `hatali` olarak sınıflandırır. Şüpheli tekrarlar ve hatalı satırlar hem arayüzde seçilemez hem sunucuda `409`/`422` ile reddedilir. Tekrar kontrolü hem önizlemede hem içe aktarmada, veritabanı ve dosya/paket içi kayıtlar için aynı kanonik anahtarla `(hesap_id, tarih, tutar_kurus, tur, normalize(aciklama))` uygulanır (Türkçe küçük harf ve tek boşluk normalizasyonu; boş açıklamalı eşleşmeler de tekrar sayılır, farklı açıklamalı gerçek işlemler engellenmez). Kredi kartı CSV dosyasında tür sütunu yoksa pozitif tutarlar gider (harcama) yorumlanır ve bu durum önizlemede açıkça bildirilir; iade/negatif tutarlar hatalı işaretlenir. Seçilen geçerli satırlar tek `BEGIN IMMEDIATE` veritabanı transaction'ında kaydedilir; herhangi bir hata hâlinde tüm aktarım geri alınır.
- **E5 Tekrarlayan İşlemler**: Nakit ve banka hesaplarında hem gelir hem gider şablonları, kredi kartında yalnızca gider şablonları desteklenir. Gecikmiş dönemler en eski bekleyen dönemden başlayarak işlenir; kullanıcı vadesi gelen dönemi onaylayabilir veya finansal işlem üretmeden/bakiyeyi değiştirmeden atlayabilir (`POST /tekrarlayan-islemler/{id}/atla`). Onay ve atlama istekleri hedef dönemi taşır; aynı isteğin iki kez gönderilmesi `409` döner ve sonraki dönemi etkilemez; dönem tekilliği `tekrarlayan_donem_kayitlari` (`uq_tekrarlayan_donem_kaydi`) ve `ux_islemler_tekrarlayan_donem` ile veritabanı düzeyinde korunur. Şablon ve ödeme kaynağı değişiklikleri geçmiş işlemleri etkilemez.

## Geliştirme Aşamaları

| Aşama | Kapsam | Durum |
| :--- | :--- | :--- |
| **Aşama 1** | Kök belgeler, `outputs/`, `sunucu/` & `istemci/` iskeleti, 7 ORM tablosu ve kısıtlar, `tohum.py`, `conftest.py` + temel testler | **Tamamlandı** |
| **Aşama 2** | Kayıt/giriş (e-posta yok), OAuth2 JWT, sayfa yenilemede oturumun korunması ve testleri, zorunlu ilk hesap kurulumu, profil düzenleme/şifre değiştirme, E1 profil silme (uygulama yorumu), yönetici rolü | **Tamamlandı** |
| **Aşama 3** | Nakit/banka/kredi hesap CRUD, sunucuda bakiye hesabı, eksi bakiye gösterimi, tekli/toplu 30 gün arşiv & geri yükleme & kalıcı temizlik | **Tamamlandı** |
| **Aşama 4** | Varsayılan/özel kategori arşivi ve geri yükleme, 30 gün sonu işlem koruma + SQLite şema geçişi, arka plan arşiv temizlik döngüsü (`lifespan`), gider odaklı aylık bütçeler (E3 `UniqueConstraint` ve `func.sum`+`group_by`), süzgeçli/sayfalı işlemler, `12,50` kuruş dönüşümü | **Tamamlandı** |
| **Aşama 5** | Kredi kartı ekstre/limit/asgari/faiz girişi, nakit/banka ödemesi (yetersiz bakiye engeli, asgari altı uyarı, özel ödeme sınırı, tek transaction), faiz devri (`"Kredi Faizi"` ayrı kalem, tek sayım, mükerrer dönem & kilitli ekstre koruması) | **Tamamlandı** |
| **Aşama 6** | `GET /raporlar/genel-bakis`, Genel Bakış paneli (ay seçici, aylık gelir/gider/net, ay bağımsız nakit/banka/kredi borcu ve net bakiye, kategori dağılım grafiği & tablosu, %80 turuncu / %100 kırmızı bütçe çubukları, hesap kartları, son 5 işlem, kısa yollar, mobil alt gezinme) | **Tamamlandı** |
| **Aşama 7** | E4 CSV dışa aktarma & sütun eşleştirmeli/önizlemeli/şüpheli tekrarlı/atomik banka ekstresi içe aktarma; E5 kullanıcı onaylı & atlanabilir tekrarlayan işlemler | **Tamamlandı** |
| **Aşama 8** | E1 güvenlik sertleştirme (tehdit modeli, `/auth/token` hız sınırı, güvenlik başlıkları, gövde sınırı, genel 500, JSON günlükleme), tam IDOR ve yetki testleri | Beklemede |
| **Aşama 9** | E2 Docker Compose (`nginx` + kalıcı SQLite hacmi) + GitHub Actions CI/CD, teslim `README.md`, PDF rapor & demo hazırlığı | Beklemede |
