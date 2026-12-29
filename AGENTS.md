# IST4017 Proje 5 — Kişisel Bütçe Takibi Çalışma Kuralları

Bu belge, Antigravity çalışma alanındaki geliştirme, mimari, güvenlik ve teslim kurallarını özetler.

## 1. Birincil Kaynaklar ve Klasör Düzeni
- Birincil gereksinim kaynağı: ders dönemi proje PDF'si (Bölüm 5 ve Bölüm 7) ile `outputs/IST4017_Proje5_Guncel_Proje_Raporu.md` ve `outputs/IST4017_proje_briefi.md`.
- Kod stili referansı: `tdelphi1981/IST4017-Web-Programlama-2026-2027` ders deposu (iş mantığı kopyalanmaz, yalnızca mimari ve adlandırma biçimi örnek alınır).
- PDF s. 34 teslim düzeni gereği depo kökünde `sunucu/` ve `istemci/` klasörleri kullanılır.

## 2. Teknoloji Yığını ve Yasaklı Alternatifler
- **İstemci**: React 19, TypeScript, Vite, `react-router` ve düz CSS.
- **Sunucu**: Python 3.12, FastAPI, Pydantic 2, SQLAlchemy 2 (`Mapped`, `select()`), SQLite.
- **Kimlik doğrulama**: `bcrypt`, `PyJWT`, OAuth2 password akışı, `pydantic-settings`.
- **Test**: `pytest` + FastAPI `TestClient`; istemcide `npx tsc --noEmit` ve `npm run build`.
- **Kesinlikle kullanılmaz**: `passlib`, `python-jose`, `SQLModel`, `Redux`, hazır admin paneli, SQLAlchemy 1.x `db.query()`, Pydantic v1 `orm_mode`/`from_orm`, `react-router-dom`.

## 3. Adlandırma ve Kod Stili
- Kod içi tanımlayıcılarda Türkçe ASCII adlandırma kullanılır (Türkçe özel karakterler `ç, ğ, ı, ö, ş, ü` tanımlayıcı adlarına konmaz).
- Python modül, fonksiyon ve sütun adları `snake_case`; React bileşenleri `PascalCase`; TypeScript değişken ve fonksiyonları `camelCase` yazılır.
- SQLAlchemy ORM modelleri (`app/orm_modeller.py`) ile Pydantic girdi/çıktı modelleri (`app/modeller.py`, `KamelModel` tabanlı) ayrı tutulur.
- İş kurallarının ve güvenlik kararlarının nedenini açıklayan kısa Türkçe docstring/yorumlar yazılır.

## 4. Korunan Ürün, Gizlilik ve Güvenlik Kuralları
- **Kayıt alanları**: Kayıtta e-posta alınmaz; `ad`, `soyad`, `kullanici_adi`, `sifre` kullanılır.
- **Para birimi**: Tüm parasal alanlar kuruş cinsinden tamsayı (`int`) saklanır; istemcide Türkçe ondalık girişi (`12,50`) kuruşa çevrilir.
- **İki rol ve yönetici gizliliği**: `kullanici` kendi verisini yönetir; `yonetici` yalnızca varsayılan kategorileri yönetir ve kişisel ayrıntı içermeyen anonim özetleri görür. Yöneticinin kişisel hesap/işlem/bakiye görmesi sunucu katmanında yasaktır.
- **Sahiplik denetimi**: Başkasının finansal kaydına her istek (okuma dâhil) `404` döner; kimliksiz istek `401`, rol yetkisizliği `403` üretir.
- **Oturumun sayfa yenilemede korunması (Aşama 2)**: Giriş sonrasında sayfa yenilendiğinde oturum bilgisi korunur; Aşama 2 kapsamında uygulanır ve test edilir.
- **Kredi hesabı ve ortak bakiye formülü**: `nakit`, `banka` ve `kredi` hesaplarında ortak bakiye formülü (`acilis_kurus + gelir - gider`) kullanılır; ekstre, kredi limiti, faiz devri ve 30 günlük arşiv sistemi sadeleştirme kapsamında kaldırılmıştır. Kredi hesaplarında hem `gider` (bakiyeyi düşürür/borcu artırır) hem `gelir` (bakiyeyi artırır/borcu azaltır) desteklenir. Eski veritabanlarından kalan `kredi_odemesi` satırları salt-okunur geçmiş olarak korunur ve gider raporunda ikinci kez sayılmaz; eski `kredi_faizi` kayıtları geçişte `gider` (`"Kredi Faizi"`) olarak korunur.
- **Silme korumaları ve E1 kullanıcı profili silme (uygulama yorumu)**:
  - İşlem geçmişi veya tekrarlayan işlem şablonu bağlı finans hesabı (`409`) ile işlem/bütçe/tekrarlayan şablonda kullanılmış varsayılan kategori (`409`) silinemez; kullanılmamış kayıtlar silinebilir (`204`). Kişisel kategori silindiğinde bütçe ve tekrarlayan şablonlar temizlenir; tamamlanmış işlemler `kategori_id=None` ve `Silinmiş kategori: [kategori adı]` anlık adıyla korunur.
  - PDF E1'deki “hesap silinince tüm verinin silinmesi” maddesi, kesin PDF yorumu değil **raporda açıklanacak bir uygulama yorumu** olarak **kullanıcı profilinin silinmesi** şeklinde uygulanır; kullanıcı profilini sildiğinde bağlı tüm veriler anında kalıcı silinir.
- **Gizli bilgi hijyeni**: `SECRET_KEY`, `.env`, `*.db` ve `*.db.yedek_*` dosyaları Git deposuna asla eklenmez; yalnızca `.env.example` izlenir.

## 5. Aşamalı Çalışma Kuralı
- Her aşamada önce hedef ve dosya listesi özetlenir; aşama tamamlanıp doğrulamalar çalıştırıldıktan sonra kullanıcıya raporlanır ve bir sonraki aşamaya geçmeden onay beklenir.

## 6. Arayüz Düzenleme Kuralları
- Mevcut proje kapsamı, çalışan işlevler ve ders gereksinimleri korunur.
- İstemcide React 19, TypeScript, Vite, `react-router` ve düz CSS kullanılmaya devam edilir.
- Yalnızca kullanıcının istediği ekran ve bileşenlerde arayüz değişiklikleri yapılır; istenmeyen özellikler eklenmez.
- Backend, API sözleşmeleri ve finans hesaplama/güvenlik kuralları kullanıcının izni olmadan değiştirilmez.
- Yeni UI kütüphanesi veya bağımlılık eklenmeden önce gerekçe sunulup kullanıcı onayı alınır.
- Masaüstü, tablet ve mobil görünümlerde kullanılabilirlik, odak göstergeleri ve görsel tutarlılık korunur.
- Her arayüz değişikliği öncesinde kısa plan (özet, etkilenecek dosyalar, olası etkiler, varsa kapsam değişiklikleri) sunulup onay beklenir.
- Tamamlanan her değişiklik istemci testleri, `npx tsc --noEmit` ve `npm run build` (backend değiştiyse ilgili `pytest` testleri) ile doğrulanıp raporlanır; çalıştırılmayan veya tarayıcıda kontrol edilemeyen durumlar açıkça belirtilir.
- `main` dalında doğrudan geliştirme yapılmaz; arayüz düzenlemeleri için ayrı bir feature dalı kullanılır.
- Kullanıcının izni olmadan commit, merge veya push yapılmaz; `.env`, `*.db`, `.venv`, `node_modules`, `dist` ve `.vscode` dosyaları commit'e eklenmez.
