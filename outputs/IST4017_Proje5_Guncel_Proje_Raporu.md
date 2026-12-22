# IST4017 Proje 5 — Güncel Proje Raporu

**Proje:** Kişisel Bütçe Takibi  
**Ders:** Web Programlama (IST4017), 2026–2027 Güz  
**Rapor durumu:** Kapsam ve temel uygulama kararları kullanıcı tarafından onaylandı. Aşama 1–9 ve tüm web arayüzü düzenlemeleri tamamlandı. Aşama 9 commit'i (`2f1971d`) için GitHub Actions canlı Docker/CI doğrulaması (`nginx` + sabit güvenilir vekil IP `172.30.0.10` + `--force-recreate` SQLite kalıcılık testi) yeşil sonuç vermiştir. Yeni arayüz düzenlemelerini içeren kapanış commit'i için GitHub Actions doğrulaması push sonrasında yapılacaktır. Yerelde Docker kurulu değildir; ekran görüntüleri, ekran görüntülü nihai PDF, sesli demo video kaydı, Teams ekip/tarih bilgisi ve öğrenci YZ kullanım beyanı onayı henüz tamamlanmamıştır.

## 1. Proje özeti

Kullanıcıların nakit, banka ve kredi hesaplarını; gelir/gider hareketlerini; aylık bütçelerini ve kredi kartı ekstre/ödemelerini takip ettiği kişisel finans web uygulaması. Her kullanıcı yalnız kendi finansal verisini görebilir. Yönetici varsayılan kategorileri ve kişisel işlem ayrıntısı içermeyen sayısal özetleri yönetir.

Bu raporda **PDF’de zorunlu** olan gereklilikler ile kullanıcının seçtiği ek kapsam ayrıdır. Kredi ekstresi/ödeme/faiz modeli kullanıcının ek özelliğidir. CSV, otomatik tekrarlayan işlemler, Compose/CI, SQL toplamaları ve güvenlik maddeleri PDF’deki ek puan kapsamıdır.

## 2. Kullanıcılar, kayıt ve profil

- Mevcut kullanıcı kullanıcı adı ve şifresiyle giriş yapar; yeni kullanıcı kayıt olur.
- Kayıtta ad, soyad, kullanıcı adı ve şifre alınması tasarlanıyor. Kullanıcı ID’si sistem tarafından üretilir; kullanıcıya rol seçtirilmez.
- Yeni kullanıcı ilk finans hesabını oluşturma adımını atlayamaz. Nakit, banka veya kredi hesabı seçebilir. Sonradan başka hesaplar eklenebilir.
- Profil ekranından kayıt sırasında girilen kişisel bilgiler düzenlenebilir ve şifre değiştirilebilir.
- Rol denetimi API tarafında yapılır: kimliksiz istek `401`, yetkisiz istek `403`.
- Yönetici kullanıcıların kişisel işlem kayıtlarını ve bakiyelerini göremez.

## 3. Uygulama panelleri

### Genel Bakış

- `+ Gelir Ekle` / `+ Gider Ekle` kısa yollarının sağında sade `← Önceki · Ay · Sonraki →` ay seçici (`?ay=YYYY-MM` URL eşitlemeli) ve gelir, gider, dönem neti özeti.
- Nakit/banka varlıkları, kredi kartı borcu ve borç düşülmüş net bakiye ayrı ve ay seçiminden bağımsız gösterilir.
- Kategori bazında aylık harcama dağılımı düz CSS pasta grafiği, yan lejant ve ayrıntılı tablo ile sunulur (`390×844` ve `320×568` dar ekranlarda yatay taşmasız).
- Kompakt bütçe kullanım çubukları: %80 üstü turuncu, %100 üstü kırmızı.
- Masaüstünde eşit yükseklikte, dikey kaydırmalı Son İşlemler ve Aktif Hesaplar kartları.

### İşlemler

- Üstte başlık, kayıt sayısı rozeti ve `+ Yeni İşlem Ekle` düğmesi; kompakt araç çubuğunda tarih, hesap, kategori ve işlem türü filtreleri (`Süzgeçleri Temizle` ile sayfa 1'e dönüş).
- Masaüstünde tam genişlikte tablo, mobilde okunabilir kart görünümü ve sayfalama; CSV dışa/içe aktarma düğmeleri sayfanın altında kompakt bir kartta yer alır.
- İşlem formunda `Nakit`, `Banka`, `Kredi Kartı`, `Gelir` ve `Gider` Türkçe etiketleri kullanılır; tutar Türkçe ondalık biçiminde alınır (`12,50`), kuruş cinsinden pozitif tamsayı saklanır. Kredi faizi ve ödemesi satırlarında mükerrer rozet gösterilmez.
- Her kaydın sahibi denetlenir; başka kullanıcıya ait kaynak okuma dahil `404` döner.

### Hesaplar

- Üstte 4 özet kutusu; masaüstünde solda hesap ekleme/düzenleme formu, sağda Aktif Hesaplar ve 30 Günlük Arşiv listesi (mobilde alt alta).
- Hesap türleri nakit, banka ve kredi; ad ve açılış bakiyesi tutulur. Güncel bakiye sunucuda hesaplanır.
- Kredi kartı borç miktarı olarak gösterilir; kullanıcı ayrıca kredi limitini girer ve kullanım oranını görebilir.
- Hesap silme talebinde kayıt 30 gün arşivde kalır, bu sürede geri yüklenebilir ve yeni işlemlerde seçilemez. Süre sonunda hesap ve bağlı kayıtlar kalıcı silinir. Onay öncesi işlem geçmişinin de silineceği bildirilir.
- Kullanıcı tüm finans hesaplarını veya seçtiği hesap türündeki hesapları topluca arşivleyebilir. Arşivlenen hesapların geçmiş işlemleri görüntülenir; 30 gün içinde geri yüklenebilir.
- Nakit/banka hesabından yapılan gider bakiyeyi aşarsa bakiye eksiye düşebilir; eksi tutar kullanıcıya borç olarak gösterilir.

### Bütçeler, Kategoriler ve Tekrarlayan İşlemler

- **Bütçeler:** Genel Bakış ile uyumlu dönem seçici; masaüstünde solda `%80`/`%100` çubuklu ve onaylı/çift gönderim korumalı bütçe listesi, sağda seçili aya bağlı ekleme/düzenleme formu; altta E3 SQL `SUM/GROUP BY` kategori toplamları. Arşivli kategori bütçeleri salt okunurdur.
- Aylık bütçe yalnız gider kategorileri için kullanılır; aynı kullanıcı/kategori/ay için ikinci bütçe oluşturulamaz (DB bileşik benzersizlik kısıtı).
- **Kategoriler:** Masaüstünde solda `Gider` / `Gelir` sekmeli liste (varsayılan/kişisel ayrımı ve kişisel arşiv sayacıyla), sağda ekleme/düzenleme formu.
- **Kişisel kategoriler:** Arşivlenince 30 gün içinde geri yüklenebilir; bu sürede yeni işlemlerde seçilemez. Geçmiş işlemler, bağlı bütçeler ve tekrarlayan işlem kuralları görüntülenebilir; arşivli kategoriyle yeni işlem veya bütçe/tekrarlayan işlem üretimi yapılamaz. 30 gün sonunda kategori, bağlı bütçeler ve tekrarlayan işlem kuralları silinir. Tamamlanmış işlemler silinmez: tutar ve tarih korunur, kategori bağlantısı kaldırılır ve kategori adı `Silinmiş kategori: [kategori adı]` biçiminde geçmişte gösterilir.
- **Yönetici varsayılan kategorileri:** Kişisel kategorilerden ayrı yaşam döngüsüne sahiptir. Arşivlenmiş varsayılan kategori yeni işlemlerde kullanılamaz; mevcut geçmiş işlemlerinde ve ilişkili bilgilerde görünür kalır. Yönetici geri yükleyebilir. Otomatik 30 günlük kalıcı silme uygulanmaz.
- **Tekrarlayan işlemler:** Üstte oluşturma/düzenleme formu; altında masaüstünde yan yana şablon listesi ve onay bekleyen işlemler kartları (`Onayla` / `Bu Dönemi Atla`).

### Profil ve yönetim

- **Profil:** Üstte rol etiketli özet kutuları (`Standart Kullanıcı` / `Yönetici`); ortada yan yana Kişisel Bilgiler ve Şifre Değiştir kartları (UTF-8 72 bayt uyumlu doğrulama); standart kullanıcı için altta kullanıcı adı birebir eşleşmeden aktif olmayan ayrı E1 kalıcı profil silme kartı.
- **Yönetim:** 5 anonim özet kutusu, Türkçe `Gider`/`Gelir` rozetleri, onaylı arşivleme, çift gönderim kilidi ve yükleme hatasında `Tekrar Dene` desteği. Kişisel işlem ayrıntıları gösterilmez.

## 4. Kredi kartı borcu, ekstre ve ödeme

Bu bölüm ders PDF’sinin zorunlu kapsamı değildir; kullanıcı tarafından seçilen genişletmedir.

- Kredi borcu, kredi hesabı bakiyesi olarak gösterilir. Kredi limiti, toplam borç, bu ay ödenecek asgari tutar ve kalan ekstre borcu ayrı değerlerdir.
- Kullanıcı ekstre borcunu, asgari ödeme tutarını, son ödeme tarihini, aylık faiz oranını ve dönem bilgisini elle girer.
- Kredi kartıyla yapılan alışveriş, seçilen kategoriye bağlı bir gider işlemi olur ve kart borcunu otomatik artırır. Kategori harcama görünümünde ve kredi kartı borç görünümünde yer alabilir; toplam gider yalnızca bir kez sayılır. Limit aşımı için izin/uyarı akışı planlanmaz.
- Kullanıcı asgari, tam veya özel ödeme seçer. Gerçekte ödenen tutar kayda geçer. Asgariden az ödeme de kabul edilir; asgari altı uyarısı verilir.
- Ödeme kaynağını kullanıcı nakit/banka hesaplarından seçer. Yeterli bakiye yoksa ödeme kaydedilmez, hesap ve kredi borcu değişmez; kullanıcıya borcun devam ettiği bildirilir.
- Ödeme, seçili nakit/banka hesabını azaltır ve kredi borcunu aynı tutarda düşürür. Kart alışverişi gider olarak kaydedildiğinden, kart borcu ödemesi harcama bütçesine ikinci kez eklenmez.
- Harcama analizinde kategori bazında giderler ve kredi kartı harcamaları/borç ayrıntıları ayrı görünümler olur. Bu görünümler aynı kart alışverişlerini gösterebilir; genel gider toplamı bunları mükerrer saymaz. Toplam kredi kartı borcu ayrıca gösterilir.
- Kalan ekstre borcu sonraki döneme faizle devreder. Kullanıcı yeni dönem/ekstre bilgisini ve oranı girdiğinde faiz hesaplanır; aynı dönem tekrar düzenlendiğinde faiz mükerrer eklenmez. Faiz tahmini kullanıcı girdilerine dayalıdır; banka bağlantısı veya gerçek banka hesaplaması değildir.
- Faiz hareketi raporda ayrı gider olarak gösterilebilir.

## 5. Ek puan kapsamı — beş madde de seçildi

PDF bu ek maddelerden toplam en fazla 15 ek puan verilebileceğini ve toplam notun 100’ü aşmayacağını belirtiyor. Ek puan için zorunlu kapsamın çalışması ve README’de nasıl deneneceğinin anlatılması gerekiyor.

### E1 — Güvenlik sertleştirme ve silme

- Tehdit modeli: kullanıcılar arası veri sızıntısı, yetkisiz erişim, zayıf parola/kimlik doğrulama, zararlı istekler ve gizli bilgi sızıntısı.
- Giriş uç noktasında hız sınırlaması.
- Uygun güvenlik başlıkları.
- **PDF’de zorunlu (E1):** “Hesap silinince tüm verinin silinmesi.” **Uygulama yorumu:** bunu kullanıcı hesabının silinmesi olarak uygula ve kullanıcıya bağlı tüm verileri kalıcı sil; bu işlem, kullanıcının seçtiği finans hesabı/kategori için 30 günlük arşiv politikasından ayrıdır. Finans hesabı veya kategori silme talebi 30 gün arşivlenir, bu sürede geri alınabilir/yeni işlemde kullanılamaz ve süre sonunda bağlı kayıtlarla kalıcı silinir. Bu yorumu raporda açıkça belirt.

### E2 — Docker Compose ve GitHub Actions

- Docker Compose ile uygulamanın geliştirme/teslim ortamında ayağa kalkması.
- GitHub Actions her push’ta backend pytest testlerini, TypeScript denetimini ve frontend build’ini çalıştırır.
- README’de tek komutla başlatma, ortam değişkenleri ve test çalıştırma açıklanır.

### E3 — SQL toplamaları ve veritabanı kısıtı

- Aylık rapor SQLAlchemy `func.sum` ve `group_by` ile tek sorguda kategori bazında hesaplanır.
- Bütçe tekilliği uygulama kontrolüne ek olarak bileşik DB `UniqueConstraint` ile korunur: `(kullanici_id, kategori_id, ay)`.
- Çakışma hatası kullanıcıya doğru durum koduyla çevrilir.

### E4 — CSV dışa/içe aktarma

- Dışa aktarma FastAPI `Response` ve `media_type="text/csv"` kullanır; dışa aktarılan satırlar yalnız giriş yapan kullanıcıya aittir.
- Kullanıcı banka ekstresi CSV dosyasındaki sütunları uygulama alanlarıyla eşleştirerek işlemleri toplu içe aktarabilir. Gerçek banka senkronizasyonu yapılmaz.
- İçe aktarmadan önce dosya önizlemesi ve satır doğrulaması sunulur. Satırlar `aktarılabilir`, `şüpheli tekrar` veya `hatalı` olarak işaretlenir; kullanıcı geçerli satırları seçip onaylar.
- Seçilen satırlar tek veritabanı transaction’ında kaydedilir. Kaydetme sırasında hata oluşursa seçilen satırların hiçbiri eklenmez; seçilmeyen, şüpheli veya hatalı satırlar eklenmez.

### E5 — Aylık tekrarlayan işlemler

- Kullanıcı kira/abonelik gibi işlem şablonu oluşturur: açıklama, gider kategorisi, hesap, tutar, başlangıç ve tekrar bilgisi.
- Vadesi gelen işlem için kullanıcıya bildirim gösterilir. Kullanıcı işlemin gerçekleştiğini onaylayınca kayıt oluşturulur ve ilgili bakiye/borç güncellenir.
- Kullanıcı her tekrarlayan kural için kullanılacak hesabı/ödeme kaynağını seçer; bu seçimi daha sonra düzenleyebilir.
- Her kural ve dönem için tek kayıt oluşturulur; aynı dönem ikinci kez onaylanamaz. Oluşan kayıt normal işlem listesinde ve bütçe raporunda görünür.

## 6. Önerilen veri modeli

Kaynak PDF’de önerilen tablolar ve ek özellikler için gerekli genişletmeler:

- `kullanicilar`: kullanıcı adı, parola özeti, rol, ad, soyad.
- `hesaplar`: kullanıcı, ad, tür, açılış bakiyesi kuruşu, silinme/arşiv tarihi; kredi limiti gerekirse limit kuruşu.
- `kategoriler`: kullanıcı (boşsa varsayılan), ad, gelir/gider türü ve arşiv zamanı. Kişisel kategorilerde ayrıca kalıcı silme zamanı tutulur; varsayılan kategoriler arşiv zamanını tutar ve otomatik kalıcı silme tarihi almaz.
- `islemler`: kullanıcı, hesap, isteğe bağlı kategori bağlantısı, kategori adı anlık görüntüsü, pozitif tutar kuruşu, tarih, açıklama, işlem kaynağı. Kişisel kategori kalıcı silinirken tamamlanmış işlemin kategori bağlantısı boşaltılır; kategori adı anlık görüntüsü geçmiş etiketi oluşturmak için korunur.
- `butceler`: kullanıcı, kategori, ay, sınır kuruşu; kullanıcı/kategori/ay tekilliği.
- `kredi_ekstreleri`: kredi hesabı, dönem, ekstre borcu, asgari tutar, son ödeme tarihi, aylık oran, ödeme ve faiz bilgisi.
- `tekrarlayan_islemler`: kullanıcı, hesap, kategori, tutar, açıklama, sıklık, başlangıç/sonraki üretim tarihi, aktiflik.
- Kredi kartı alışverişleri, kredi ödemeleri ve CSV içe aktarma için işlem türü/bağlantı bilgileri raporda çift sayımı önleyecek şekilde modellenir.
- Tekrarlayan işlemlerde vadesi gelen onay bekleyen kayıtlar, kural/dönem tekilliği korunarak izlenir; kullanıcı onayı ve işlem oluşturma atomik yapılır.

Para alanları kuruş cinsinden tamsayı saklanır. Gizli anahtar `.env`’den okunur; `.env.example` tutulur, gerçek `.env` ve `*.db` depoya eklenmez.

## 7. Teknoloji ve teslim gereklilikleri

**PDF’de belirtilen yığın:** React 19 + TypeScript + Vite + `react-router`; düz CSS; Python 3.12 + FastAPI + Pydantic 2; SQLAlchemy 2 + SQLite; bcrypt + PyJWT + OAuth2 password akışı; pytest + FastAPI TestClient; Node.js 24 LTS (en az 22), npm ve Python `venv`.

**Ortak zorunlu teslim/kalite:** En az iki rol, beş React sayfası, üç kullanıcı dışı tablo, iki 1–N ilişki, en az bir veritabanı kısıtı, sayfalı bir liste uç noktası, kaynak başına Pydantic giriş/çıkış modelleri, camelCase JSON, en az 15 pytest testi (en az beş yetki/sahiplik testi), `npx tsc --noEmit`, `npm run build`, her rolden örnek hesap içeren tek komutluk tohum verisi.

Teslim paketi: GitHub deposu, kurulum/test ve her rol için demo hesabı içeren README, 4–8 sayfa rapor, 3–5 dakika sesli demo. Demo kayıt/giriş/çıkış, oturumun yenilemede korunması, temel akış, `401/403`, `409/422` ve test çıktısını göstermeli. Ekip ve tarih Teams’te duyurulacak.

## 8. Kodlama için yol haritası

1. **Proje iskeleti:** Antigravity’de yeni bir repo aç; PDF s. 34 teslim koşuluna göre kökte `sunucu/` ve `istemci/`, `.gitignore`, `.env.example` ve kurulum notları oluştur. Teknoloji sürümlerini sabitle.
2. **Veri modeli ve giriş:** SQLAlchemy tabloları, SQLite bağlantısı, kullanıcı kaydı/girişi, bcrypt/PyJWT, roller, ilk finans hesabı onboarding’i ve rol başına tohum kullanıcıları.
3. **Hesap/kategori/işlem API’si:** CRUD uç noktaları, kullanıcı sahipliği filtresi, `404/409/422` davranışları, hesap ve kişisel kategori arşivleme/geri alma. Kişisel kategori süresi dolunca bütçe ve tekrarlayan şablon silinir; tamamlanmış işlemler kategori adı anlık görüntüsüyle korunur. Yönetici varsayılan kategorileri arşivlenir/geri yüklenir ve geçmiş kayıt kullanımı varsa kalıcı silinemez.
4. **Bütçe ve analiz:** Aylık bütçeler, bileşik `UniqueConstraint`, tek SQL `func.sum` + `group_by` raporu, filtreli/sayfalı işlem listesi ve dashboard API’si.
5. **Temel arayüz:** Giriş/kayıt, Genel Bakış, İşlemler, Hesaplar, Bütçeler, Kategoriler, Profil ve yönetici sayfası; mobil alt gezinme ve boş/yükleme/hata durumları.
6. **Kredi borcu akışı:** Elle ekstre/limit/asgari tutar/faiz girdileri, kullanıcı tarafından seçilen nakit/banka ödeme hesabı, gerçek ödeme hareketi, asgari altı uyarısı ve dönem devri. Rapor ve bütçede çift sayımı engelle.
7. **CSV:** Dışa aktarma; banka ekstresi CSV yükleme, önizleme, satır doğrulama, olası yinelenenleri işaretleme ve kullanıcı onayından sonra içe alma.
8. **Tekrarlayan işlemler:** Aylık şablonlar, vade bildirimi ve kullanıcı onayıyla işlem oluşturma. Kullanıcı hesap/ödeme kaynağını seçebilir ve sonradan değiştirebilir; aynı kural/dönem için ikinci kayıt oluşturulamaz.
9. **Güvenlik ve yaşam döngüsü:** Tehdit modeli, login rate limit, CSP/X-Content-Type-Options/frame/referrer güvenlik başlıkları (HSTS yalnız HTTPS dağıtımında), 30 günlük arşiv ve zamanlanmış kalıcı temizlik. Kişisel kategoriler için arşiv ve kalıcı silme zamanları kaydedilir; varsayılan kategorilerde arşiv zamanı tutulur, otomatik kalıcı silme zamanı uygulanmaz. Uygulama çalışırken süresi dolan kişisel kategorileri temizleyen arka plan görevi çalışır; uygulama yeniden başladığında süresi geçmiş kayıtlar ilk fırsatta temizlenir.
10. **Dağıtım ve teslim:** Docker Compose (API, istemci/web ve kalıcı SQLite volume); GitHub Actions’ta her push için pytest, TypeScript denetimi ve frontend build; README, rapor ve demo.

### Kodlama sırasında kullanılacak varsayılanlar

- Aylık faiz kullanıcıdan yüzde biçiminde (ör. `%3,00`) alınır; dönem devredince (`POST /kredi-ekstreleri/{id}/faiz-uygula` veya sonraki dönem açılışı) yalnızca önceki ekstrede tanımlı oran üzerinden ödenmemiş kalan borca (güncel kart borcuyla sınırlı) bir kez uygulanır (`%0` ise faiz oluşmaz), sonraki dönemin ilk günü (`YYYY-AA-01`) tarihli `"Kredi Faizi"` hareketi yazılır ve sonuç kuruşa en yakın tam sayıya (`ROUND_HALF_UP`) yuvarlanır. Faiz uygulanmış ekstrenin borç/asgari/faiz oranı sonradan değiştirilemez ve bu eski ekstreye yeni ödeme alınamaz; ekstre borcu güncel kart borcunu aşamaz, daha yeni dönem varken geçmiş döneme ekstre eklenemez ve tekrar hesaplama aynı döneme ikinci faiz kaydı eklemez (`ux_islemler_kredi_faiz_ekstre`). Özel ödeme tutarı kalan ekstre borcunu ve güncel kart borcunu aşamaz; ödeme kaydı, ekstre güncellemesi ve bakiye kontrolü tek veritabanı transaction'ında yürütülür. Ödeme kaynağı olan nakit/banka hesabı 30 günlük arşiv sonunda kalıcı silindiğinde kredi ödemesi kaydı `hesap_id=None` ve `hesap_adi_anlik` ile korunarak kart borcu/ekstre tutarlılığı bozulmaz.
- CSV içe aktarmada yüklenen dosya tümü belleğe alınmadan 64 KB parçalarla okunur ve 2 MB sınırı aşıldığında `413` ile reddedilir. Kullanıcı sütunları eşleştirir; satırlar `aktarilabilir`/`supheli_tekrar`/`hatali` olarak önizlenir. Şüpheli tekrar kontrolü hem önizlemede hem içe aktarmada (veritabanı ve dosya/paket içi) aynı kanonik anahtarla `(hesap_id, tarih, tutar_kurus, tur, normalize(aciklama))` yapılır; büyük/küçük harf ve fazla boşluk farkları normalize edilir, boş açıklamalı eşleşmeler tekrar sayılır, aynı gün/tutardaki farklı açıklamalı gerçek işlemler yanlışlıkla engellenmez. Şüpheli tekrarlar ve hatalı satırlar arayüzde seçilemez, sunucuda da `409`/`422` ile reddedilir. Kredi kartı CSV dosyasında tür sütunu seçilmezse pozitif tutarlar gider (harcama) kabul edilir ve önizlemede açıkça belirtilir; negatif/iade satırları hatalı işaretlenir. Kullanıcının seçtiği geçerli satırlar tek transaction’da yazılır; herhangi bir yazma hatasında tüm seçili aktarım geri alınır.
- Tekrarlayan işlemlerde nakit ve banka hesapları için gelir ve gider şablonları, kredi kartında yalnızca gider şablonları desteklenir. Vadesi gelen/gecikmiş işlemler en eski dönemden başlayarak kullanıcıya bildirilir; işlem yalnız kullanıcı hedef dönemi belirterek onaylayınca oluşturulur. Kullanıcı finansal işlem üretmeden/bakiyeyi değiştirmeden "Bu Dönemi Atla" işlemini de uygulayabilir. Seçilen hesap/ödeme kaynağı sonradan düzenlenebilir ve şablon değişiklikleri geçmiş işlemleri etkilemez; aynı döneme yönelik yinelenen onay/atlama istekleri uygulama ve veritabanı (`tekrarlayan_donem_kayitlari` `uq_tekrarlayan_donem_kaydi` ile `ux_islemler_tekrarlayan_donem`) düzeyinde `409` ile engellenir.
- Nakit/banka giderleri hesap bakiyesini aşarsa eksi bakiye oluşabilir ve bu tutar borç olarak gösterilir.
- Docker Compose SQLite dosyasını kalıcı volume’da tutar. Gerçek `.env` ve veritabanı dosyası depoya girmez.

### Aşama 4 için kabul ölçütleri: kategori arşivi ve kalıcı silme

- Kişisel kategori arşivlenince arşiv zamanı ve kalıcı silme zamanı kaydedilir; 30 gün dolmadan geri yüklenebilir.
- Arşivli kişisel kategori yeni işlem, bütçe veya tekrarlayan işlem üretiminde kullanılamaz; mevcut bağlı bilgiler okunabilir.
- 30 gün dolunca kategori, bütçeleri ve tekrarlayan işlem şablonları silinir; oluşmuş işlemlerin tutar/tarih alanları korunur ve kategori adı `Silinmiş kategori: [kategori adı]` olarak gösterilir.
- Varsayılan kategoriyi arşivleme yeni kullanımını engeller; geçmiş kayıtlar ve ilişkili bilgiler görünür kalır. Yönetici geri yükleyebilir. Kullanılmış varsayılan kategori geçmiş kullanıcı verisini silerek kaldırılamaz.
- Testler bu davranışları hem kişisel hem varsayılan kategoriler için, başka kullanıcıların verisinin etkilenmediğini de doğrulayarak kapsar.

Bu varsayılanlar yeni ürün özellikleri eklemez; uygulama detaylarını başlatmak için kullanılan proje kararlarıdır. Geliştirme sırasında kullanıcı değiştirebilir.
