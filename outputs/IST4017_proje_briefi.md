# IST4017 proje durumu

## Şu an

- Ders/proje: Web Programlama (IST4017), 2026–2027 Güz.
- Proje seçimi: **5 — Kişisel Bütçe Takibi** (kullanıcı tarafından seçildi).
- Ekip ve teslim tarihi: PDF’ye göre Microsoft Teams’te duyurulacak; burada henüz doğrulanmadı.
- Kaynak ve gereklilik özeti: [IST4017 proje briefi](outputs/IST4017_proje_briefi.md).

## Kararlar

- Seçilen konu: Kişisel Bütçe Takibi.
- Temel tasarım ilkeleri: finansal veriler kullanıcıya özeldir; tutarlar kuruş cinsinden tamsayı tutulur; sahiplik filtresi tüm veri erişim katmanında uygulanır.
- Kodlama aracı tercihi: kullanıcı Antigravity kullanacak.
- **PDF teslim klasörleri:** Resmî PDF s. 34 kökte `sunucu/` ve `istemci/` klasörlerini istiyor. Önceki yanıttaki `server/` ve `client/` önerisi yanlıştı; PDF ve bu çalışma alanındaki raporlar esas alınmalı.
- **Harici öneri (ders deposu stil incelemesi):** [Dersin GitHub örnekleri](https://github.com/tdelphi1981/IST4017-Web-Programlama-2026-2027) kod biçimi için referans alınacak. Türkçe ve amaca dönük adlandırma; React'te PascalCase bileşenler, ayrı tip/veri/bileşen/context/hook dosyaları; Python'da `snake_case`, FastAPI rotalarının modüllere ayrılması, ORM ile Pydantic modellerinin ayrılığı ve özellik bazlı testler Antigravity promptuna eklendi. Bu depo, proje PDF'sindeki gerekliliklerin yerine geçmez.
- Kullanıcı masaüstü ve mobil finans uygulaması örnek görselleri paylaştı; görseller ekran düzeni için referans, proje gereksinimi değil.
- Kullanıcı kredi hesabında bakiyenin borç olarak gösterilmesini ve asgari ödeme seçildiğinde kalan borcun faizle sonraki aya devrini istedi. Bu, ders PDF’sinin zorunlu kapsamından ayrı özel özellik olarak taslaklandı.
- Kullanıcı ekstre borcu, asgari ödeme tutarı, son ödeme tarihi ve aylık faiz oranının elle girileceğini onayladı.
- Kredi kartı ödemesi gerçek işlem olacak: kaynak nakit/banka bakiyesi azalacak, kredi borcu ödenen tutar kadar düşecek; ödeme gider bütçesinde ikinci kez sayılmayacak.
- Asgariden az ödeme kaydedilecek ve uyarı gösterilecek; kalan borç faizle devredecek.
- Özet ekranda kredi borcu ayrı gösterilecek ve net bakiyeden düşülecek; kredi limiti elle girilecek.
- Kullanıcı hesap/kategori silince kayıtlar 30 gün arşivde tutulacak, sonra ilişkili verilerle birlikte kalıcı silinecek.
- Bütçe ve aylık kategori harcama analizi gider kategorilerine odaklanacak.
- Yeni kayıt akışında ilk finans hesabı atlanamayacak; profil, kayıt sırasında girilen kullanıcı bilgilerini düzenleyecek.
- Kredi ödeme kaynağını kullanıcı seçer; yetersiz bakiye varsa ödeme kaydı yapılmaz ve borç olduğu gibi kalır.
- Faiz, kullanıcının girdiği dönem/ekstre bilgileriyle sonraki dönem kaydı sırasında hesaplanır; mükerrer faiz eklenmemelidir.
- Profilde şifre değiştirme bulunur.
- Kredi kartı alışverişi kategoriye bağlı gider kaydı oluşturur ve kart borcunu artırır; kategori ve kart görünümleri aynı işlemi gösterebilir ama gider toplamı bir kez sayar. Limit aşımı akışı planlanmıyor.
- Nakit/banka giderleri bakiyeyi aşabilir; eksi bakiye borç olarak gösterilir.
- Kullanıcı tüm finans hesaplarını veya belirli hesap türlerini arşivleyebilir. Hesap/kategori arşivi 30 gün geri yüklenebilir; arşivliyken yeni işlem yapılamaz, geçmiş işlemler görüntülenir; süre bitince kayıtlar bağlı verilerle silinir.
- Banka ekstresi CSV sütunları kullanıcı tarafından eşleştirilir; satırlar önizleme/doğrulama/tekrar kontrolünden sonra seçilip onaylanır. Seçili satırların kaydı tek transaction’dır; hata halinde tüm aktarım geri alınır.
- Tekrarlayan işlem vadesinde bildirim verir; kullanıcı onaylayınca seçtiği hesaba/ödeme kaynağına kaydedilir. Kaynak sonradan değiştirilebilir; aynı dönem ikinci kez kaydedilmez.
- Kullanıcı Proje 5’in beş ek puan maddesinin tamamını yapmayı seçti.

## Yapılacaklar

1. Teams duyurusundan ekip büyüklüğünü ve teslim tarihini eklemek.
2. Proje 5 gereksinimlerini veri modeli, API ve arayüz görevlerine bölmek.
3. Ortak kimlik doğrulama, test, tohum verisi ve teslim gereklilikleri için tamamlanma planı çıkarmak.
4. Panel akışlarını ve özellik kapsamını kullanıcıyla netleştirmek; kodlamaya bu tasarım tamamlandıktan sonra başlamak.
5. [Güncel Proje 5 raporundaki](outputs/IST4017_Proje5_Guncel_Proje_Raporu.md) kalan uygulama ayrıntılarını netleştirmek.
6. E1’deki “hesap silinince” ifadesini kullanıcı profilinin silinmesi olarak yorumlama kararını teslim raporunda açıkça **uygulama yorumu** diye belirt; kesin PDF yorumu gibi sunma.

## Tamamlananlar

- PDF kalıcı kaynak olarak `sources/` altına alındı.
- Altı proje seçeneği ve ortak teslim/puanlama kuralları özetlendi.
- Yeni PDF’ler için tekrar edilebilir özetleme yönergesi eklendi.
- Kullanıcı Proje 5: Kişisel Bütçe Takibi konusunu seçti.
- İlk ekran/panel taslağı ve kullanıcı akışları oluşturuldu; uygulama kapsamı henüz kullanıcı tarafından onaylanmadı.
- Beş ek puan özelliği çalışma kapsamına eklendi.
- Uygulama ayrıntıları için varsayılanlar ve aşamalı kodlama sırası güncel Proje 5 raporuna eklendi.
- Ders deposunun örnek kod stili incelendi; Antigravity'nin önce plan sunup onay beklemesi ve sonrasında bu stile uyması için prompt hazırlandı.
- Resmî PDF’nin teslim klasörleri s. 34’ten doğrulandı; özet ve proje yol haritasındaki yanlış `server/`/`client/` ifadesi `sunucu/`/`istemci/` olarak düzeltildi.
- Kullanıcı, Proje 5 Ek Kararlar Raporu ile kredi kartı harcamaları, eksi bakiye, arşivleme, atomik CSV aktarımı ve kullanıcı onaylı tekrarlayan işlemler kararlarını netleştirdi.
