# IST4017 Proje 5 — 3–5 Dakikalık Backend Odaklı Sesli Demo Senaryosu

> **Durum:** **Sesli demo video kaydı henüz çekilmemiştir.** Bu belge, sadeleştirilmiş ve E5 otomatik arka plan görevi eklenmiş sürüm (`feature/sadelestirme-pdf-uyumu`) için güncellenmiş zaman damgalı senaryodur.  
> **Hedef süre:** `04:30` (PDF zorunlu aralık: 3–5 dakika)  
> **Hazırlık:** İzole tohum veritabanı (`python -m app.tohum` veya `docker compose exec sunucu python -m app.tohum`), tarayıcıda temiz oturum, editörde backend dosyaları ve ikinci terminalde `pytest` komutu hazır tutulur.

---

## Backend Odaklı Kod Gösterim Sırası (Canlı Sunum İçin)

| Sıra | Dosya | Gösterilecek Bölüm / Fonksiyon | Vurgulanacak Nokta |
| :--- | :--- | :--- | :--- |
| 1 | `sunucu/app/main.py` | `yasam_dongusu`, ara katman sırası, `genel_hata_yakalayici` | Başlangıç şema geçişi, E5 başlangıç yakalama + `60 sn` arka plan görevi ve güvenli `500` maskelemesi. |
| 2 | `sunucu/app/rotalar/*.py` | 10 aktif router (`auth`, `profil`, `hesaplar`, `kategoriler`, `butceler`, `islemler`, `csv_aktarim`, `tekrarlayan_islemler`, `raporlar`, `yonetim`) | `401`/`403`/`404` yetki sınırları, OpenAPI uyumu, `X-Toplam-Kayit`. |
| 3 | `sunucu/app/modeller.py` | `KamelModel`, `tarih_bicimini_dogrula`, `Tekrarlayan*`, `GenelBakisCikti` | Pydantic 2 giriş/çıkış doğrulaması, kuruş cinsinden `int` tutarlar ve UTF-8 72 bayt şifre kontrolü. |
| 4 | `sunucu/app/orm_modeller.py` | 7 ORM tablosu, `UniqueConstraint`, `ux_islemler_tekrarlayan_donem` | DB düzeyinde bütçe tekilliği (E3), dönem tekilliği (E5) ve `ondelete` korumaları. |
| 5 | `sunucu/app/servisler/hesap_servisi.py` | `ozet_getir`, bakiye hesabı, silme koruması | Ortak bakiye formülü (`acilis_kurus + gelir - gider`), işlemli/şablonlu hesapta `409`. |
| 6 | `sunucu/app/servisler/islem_servisi.py` | İşlem CRUD, filtreleme, sayfalama | Türün kategoriden belirlenmesi, eski `kredi_odemesi` salt-okunur koruması. |
| 7 | `sunucu/app/servisler/rapor_servisi.py` | `aylik_kategori_toplamlari`, `genel_bakis_getir` | E3 tek SQL `func.sum` + `group_by` sorgusu; ay bağımsız güncel hesap bakiyeleri. |
| 8 | `sunucu/app/servisler/tekrarlayan_servisi.py` | `ay_ekle`, `onayla`, `atla`, `tek_sablon_otomatik_isle` | Ay sonu/artık yıl koruması, `24` dönem sınırı, `IntegrityError` eşzamanlılık güvenliği. |
| 9 | `sunucu/app/tekrarlayan_gorev.py` | `tum_otomatik_tekrarlayanlari_isle`, `tekrarlayan_kontrol_dongusu` | Şablon bazlı oturum/hata izolasyonu, `asyncio.to_thread`, hassas verisiz günlükleme. |

---

## Örnek Veri Matematiksel Etki Tablosu (`python -m app.tohum`, `ayse`, `2026-12`)

> **Önemli Sunum Notu:** Aşağıdaki **Adım 2**'de `Bonus Kart` (`kredi` türü) hesabına eklenen **`500,00 TL` gelir** kaydı, ortak bakiye formülünü (`acilis_kurus + gelir - gider`) göstermek amacıyla kullanılan bir iade/gelir girişidir. **Banka hesabından kredi kartına yapılan gerçek bir kredi ödemesi olarak tanıtılmamalıdır** (ekstre/ödeme/faiz devri sistemi sadeleştirme kapsamında kaldırılmıştır).

| Adım | İşlem / Eylem | Cuzdan (Nakit) | Vadesiz Banka | Bonus Kart (Kredi) | Net Bakiye | Aylık Gelir | Aylık Gider | Market Bütçe (1.000 TL) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Başlangıç** | `python -m app.tohum` | `650,00 TL` | `47.500,00 TL` | `-1.200,00 TL` | `46.950,00 TL` | `35.000,00 TL` | `2.050,00 TL` | `850,00 TL` (**%85** turuncu) |
| **1** | `Cuzdan` → `Market` gider (`200,50 TL`) | `449,50 TL` | `47.500,00 TL` | `-1.200,00 TL` | `46.749,50 TL` | `35.000,00 TL` | `2.250,50 TL` | `1.050,50 TL` (**%105** kırmızı) |
| **2** | `Bonus Kart` → `Ek Gelir` gelir (`500,00 TL`, *gerçek kredi ödemesi değil*) | `449,50 TL` | `47.500,00 TL` | `-700,00 TL` | `47.249,50 TL` | `35.500,00 TL` | `2.250,50 TL` | `1.050,50 TL` (**%105** kırmızı) |
| **3** | CSV içe aktarım (`Vadesiz Banka`, `-125,50 TL` `Market`) | `449,50 TL` | `47.374,50 TL` | `-700,00 TL` | `47.124,50 TL` | `35.500,00 TL` | `2.376,00 TL` | `1.176,00 TL` (**%117** kırmızı) |
| **4a** | E5 **Onaylı** (`Aylik ev kirasi`, `12.000,00 TL`, `Onayla`) | `449,50 TL` | `35.374,50 TL` | `-700,00 TL` | `35.124,50 TL` | `35.500,00 TL` | `14.376,00 TL` | `1.176,00 TL` (**%117** kırmızı) |
| **4b** | E5 **Otomatik** (`Internet Aboneligi`, `450,00 TL`, `otomatik_olustur=True`) | `449,50 TL` | `34.924,50 TL` | `-700,00 TL` | `34.674,50 TL` | `35.500,00 TL` | `14.826,00 TL` | `1.176,00 TL` (**%117** kırmızı) |

---

## Zaman Damgalı Akış (`00:00 – 04:30`)

### `00:00 – 00:40` · Mimari ve Giriş Noktası (`main.py`)
- `sunucu/app/main.py` dosyasında `yasam_dongusu`, ara katman sırası ve E5 arka plan görevini göster; `docker-compose.yml` yapısını kısaca özetle.
- İki rol (`kullanici`, `yonetici`) ve yöneticinin kişisel finansal veriyi görememesi kararını açıkla.

### `00:40 – 01:15` · Kimlik Doğrulama, Kayıt ve Oturum Koruma
- E-postasız kayıt ekranını (`/kayit`), `ayse` / `ayse1234` girişini ve `F5` sayfa yenilemede oturumun korunduğunu göster.

### `01:15 – 02:50` · Çekirdek Servisler ve E3–E5 Canlı Akış
- `hesap_servisi.py` + `/hesaplar`: ortak bakiye formülü ve `409` silme koruması.
- `islem_servisi.py` + `/islemler`: Adım 1 (Türkçe ondalık `200,50` → kuruş) ve Adım 2 (`Bonus Kart` üzerinde `500,00 TL` gelir girişinin gerçek banka→kart ödemesi olmadığını vurgula).
- `rapor_servisi.py` + `/` & `/butceler`: E3 tek SQL `func.sum` + `group_by`, CSS pasta grafiği, `%80` turuncu / `%100` kırmızı bütçe çubukları.
- E4 (`/islemler/csv`): `Aktarılabilir` / `Şüpheli Tekrar` / `Hatalı` önizlemesi ve atomik içe aktarım.
- `tekrarlayan_servisi.py` + `tekrarlayan_gorev.py` + `/tekrarlayan-islemler`: **Onaylı** (`Aylik ev kirasi`) ve **Otomatik** (`Internet Aboneligi`) modları, ikinci onayda `409`, `Bu Dönemi Atla`.

### `02:50 – 03:35` · Yetki, IDOR ve Güvenlik (`401` / `403` / `404` / `429`)
- Kimliksiz `401`, `yonetici` (`yonetici123`) ile `/yonetim` anonim özeti ve `/hesaplar` → `403`, `ayse` → `mehmet` kaydı → `404`.
- E1: `/auth/token` hız sınırı (`429` + `Retry-After`), güvenlik başlıkları ve `DELETE /profil` *(uygulama yorumu)*.

### `03:35 – 04:30` · Test Çıktısı ve Kapanış
- `sunucu/` altında `pytest -v` (**71 passed**) ve `istemci/` altında `node --test` (**18 passed**), `npx tsc --noEmit`, `npm run build` sonuçlarını gösterip sunumu kapat.

---

### Kayıt Öncesi Kontrol Listesi
- [ ] Mikrofon ses seviyesi ve ekran çözünürlüğü (`1080p`) kontrol edildi.
- [ ] Ekranda `.env`, `SECRET_KEY` veya gerçek kişisel bilgi görünmüyor.
- [ ] `Bonus Kart` gelir girişinin gerçek kredi ödemesi olmadığı sözlü olarak belirtildi.
- [ ] Süre 3:00–5:00 dakika aralığında.
- [ ] Video dosyası / bağlantısı teslim paketine eklendi.
