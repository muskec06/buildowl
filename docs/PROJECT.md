# BuildOwl — Proje Dokümanı (rev. 2)

> Planlama: claude.ai sohbeti, 8 Aralık 2026. "BuildOwl" çalışma adıdır (PlanOwl / SunOwl ailesi).
> Bu dosya yeni deponun `docs/PROJECT.md` dosyasıdır. Oturum düzeni muskec06/sunowl ile aynıdır.
> Rev. 2: kapsam tek uygulamadan modüler inşaat platformuna genişledi (finans, satınalma,
> tedarikçi, şantiye, iş planı, mobil); tasarım sistemi ve modül sözleşmesi eklendi.

## 1. Özet

BuildOwl, inşaat firmaları için modüler bir proje yönetim platformudur. Tek bir çekirdek
(kimlik, yetki, proje, belge, dosya, onay) üzerine bağımsız modüller eklenir: sözleşme ve
hakediş, ödeme ve çek, satınalma, tedarikçi, proje maliyeti, şantiye (günlük rapor, ilerleme,
fotoğraf), iş planı ve yapay zekâ asistanı. Ofiste masaüstü tarayıcıdan, şantiyede telefondan
kullanılır.

İlk sürüm, bugün Excel ile yürütülen "Sözleşme ve Hakediş Takip Listesi"nin yerini alır;
diğer modüller aynı altyapıya sırayla eklenir.

Üç tasarım hedefi:
1. Genişleyebilirlik: yeni modül, çekirdeğe ve diğer modüllere dokunmadan eklenir (bölüm 4).
2. Profesyonel ve tutarlı arayüz: tek tasarım sistemi, tüm modüller aynı kalıpları kullanır (bölüm 8).
3. Doğru rakam: her tutar saf hesap çekirdeğinden gelir ve Excel ile altın testlerle doğrulanır (bölüm 6).

BuildOwl bir muhasebe programı değildir: resmi defter, e-fatura ve banka mutabakatı kapsam
dışıdır; takip, onay ve raporlama yapar, gerekirse muhasebe yazılımıyla API/dosya ile konuşur.

## 2. İlk kullanıcı ve ölçek

| Kalem | Değer |
| --- | --- |
| Kullanıcı | Bir inşaat firması: bütçe/sözleşme ekibi, satınalma, finans, şantiye ekibi, yönetim |
| Proje | Başlangıçta 1, hedef çok proje (şantiye) |
| Sözleşme | Proje başına onlarca; birimler: İnşaat, Mekanik, Elektrik (genişleyebilir) |
| Hakediş | Sözleşme başına ayda 1 |
| Şantiye | Günlük rapor ve günde onlarca fotoğraf; zayıf bağlantıda çalışabilmeli |
| Referans veri | `Sozlesme_Takip_Listesi_v2.xlsx` (gerçek veri, altın test) · `Sozlesme_Takip_Basit_Ornek_Veri.xlsx` (8 sözleşme, 50 hakediş, örnek) |

Not: basit Excel'deki "hakediş tutarı ödenmiş sayılır" varsayımı yalnız Excel içindir;
uygulamada ödeme her zaman ayrı kayıttır.

## 3. Modüller

| Modül | Kapsam | Faz |
| --- | --- | --- |
| core (platform) | Kuruluş, proje, kullanıcı, rol ve izin, denetim kaydı, firma kartı, gider türü, konum, iş kalemi, belge altyapısı, dosya deposu, numaralama, onay akışı, bildirim, modül kaydı | 0–1 |
| calc | Saf hesap fonksiyonları: kesinti, KDV, tevkifat, mahsup, maliyet, nakit akışı | 0 |
| contract | Sözleşme, hakediş, kesintiler, avans, barter, ek iş, teminat iadesi, kesin hesap | 0–3, 9 |
| finance | Ödeme (hakedişe/siparişe/avansa dağıtım), çek (verilen/alınan, vade, durum), nakit akışı | 5 |
| procurement | Talep, teklif karşılaştırma, sipariş, teslim | 6 |
| supplier | Tedarikçi/taşeron yönetimi: sınıflandırma, belgeler, ilgili kişiler, performans değerlendirme | 6 |
| cost | Bütçe, gider türü kırılımı, taahhüt / gerçekleşen / ödenen, bitiş tahmini | 7 |
| site | Günlük şantiye raporu, ilerleme girişi, fotoğraflar, eksik iş listesi | 8 |
| schedule | İş planı: aktiviteler, bağımlılıklar, temel plan, Gantt, planlanan–gerçekleşen eğrisi | 9 |
| assistant | Doğal dille soru, rapor metni, hesap açıklaması, kullanım yardımı (salt okunur) | 11 |
| ops | Kurulum, yedek/geri yükleme, sürüm yükseltme ve geri dönüş, SSO (OIDC) | 4, 10 |
| mobile | PWA (çevrimdışı kuyruk, kamera), mağaza paketi, anlık bildirim | 8, 12 |

Kapsam dışı (şimdilik): resmi muhasebe ve e-fatura, stok/depo, bordro, metraj ve birim fiyat
pozları, kamu ihale hakediş formatları, fiyat farkı hesabı. Fatura girişi açık karardır (bölüm 13).

## 4. Modüler yapı (geleceğe dönük çekirdek)

Mimari: modüler monolit. Tek uygulama, tek veritabanı, tek dağıtım; içeride kesin sınırlar.
Mikroservis yok — bu ölçekte yalnız işletim yükü getirir.

```
buildowl/
  core/        kimlik, yetki, denetim, belge, dosya, numara, onay, bildirim, modül kaydı, olay yolu
  calc/        saf hesap fonksiyonları (veritabanı ve ağ bilmez)
  modules/<ad>/
    manifest.py     ad, sürüm, izinler, menü girişleri, belge türleri, pano bileşenleri, asistan araçları
    models.py · schemas.py · service.py · api.py · events.py · tests/
apps/web/src/
  design/      tasarım tokenları ve bileşen seti
  platform/    kabuk, liste/form/belge altyapısı
  modules/<ad>/   modül ekranları (yol ve menü manifestten)
```

Modül sözleşmesi (her modül için geçerli kurallar):
- Bağımlılık yönü: modül → core ve calc. Modül başka modülün tablosuna veya iç koduna
  dokunmaz; ihtiyaç varsa o modülün `service` arayüzünü çağırır veya olayını dinler.
- Olaylar: süreç içi olay yolu (`claim.approved`, `order.approved`, `payment.posted`,
  `progress.recorded` ...). Örnek: hakediş onaylanınca finance borç kaydı açar, cost
  gerçekleşeni günceller; contract bunları bilmez.
- Manifest: modül kendini kaydeder. Menü, izinler, belge türleri, pano bileşenleri ve asistan
  araçları manifestten okunur; çekirdekte modül adı geçen `if` yazılmaz.
- Aç/kapa: modül kuruluş bazında etkinleştirilir; kapalı modülün menüsü ve uçları görünmez.
- Şema: tek Alembic zinciri; tablo adları modül önekli (`contract_claim`, `site_photo`).
  Ortak boyutlar core'dadır (aşağıda).
- API: `/api/v1/<modül>/...`, OpenAPI'den TypeScript istemci üretilir. Yazma uçları
  `Idempotency-Key` kabul eder (çevrimdışı kuyruk için); listeler imleçli sayfalanır ve
  `updated_after` süzgeci taşır (mobil eşitleme için).
- Yeni modül ekleme adımları `docs/MODULE_GUIDE.md` içinde tek sayfa kontrol listesidir;
  `buildowl new-module <ad>` iskeleti üretir.

Ortak boyutlar (core; tüm modülleri birbirine bağlayan omurga):
- `Party` (firma kartı): taşeron, tedarikçi, çek muhatabı tek kayıt; rolleri etiketle ayrılır.
- `CostCode` (gider türü): İnşaat / Mekanik / Elektrik / Genel gider ...; ağaç yapısı.
- `Location` (konum): blok / kat / bölüm; ağaç yapısı.
- `WorkItem` (iş kalemi): iş planı aktivitesi, ilerleme girişi, fotoğraf ve sözleşme kalemi
  aynı iş kalemine bağlanabilir. Şantiye, iş planı ve maliyet bu sayede birlikte raporlanır.

Belge altyapısı (core; Frappe'deki iyi kalıpların karşılığı, bir kez yazılır, her modül kullanır):
- Durum: taslak → onayda → onaylı → iptal. Onaylı belge değiştirilmez; düzeltme = iptal + yeni.
- Otomatik numara (seri: `HKD-2026-0001`), değişiklik geçmişi, yorum, ek dosya, etiket.
- Onay akışı: belge türü + tutar limiti + rol; görev ayrılığı (hazırlayan ≠ onaylayan ≠ ödeyen).
- Liste: süzme, sıralama, sütun seçimi, kayıtlı görünüm, Excel dışa aktarma.
- Yazdırma şablonu (PDF) ve belge bağlantıları (sipariş ← talep, ödeme ← hakediş).

## 5. Veri modeli

```
Org 1─n Project 1─n Contract 1─n Claim (hakediş)
                1─n WorkItem, Location, Budget
Party 1─n Contract, PurchaseOrder, Payment, Cheque
Payment 1─n Allocation ─→ Claim | PurchaseOrder | Advance
Cheque 1─1 Payment (ödeme aracı çek ise)
Request 1─n Quote ─→ PurchaseOrder 1─n Delivery
DailyReport 1─n ProgressEntry ─→ WorkItem ;  Photo ─→ WorkItem, Location, CostCode
Activity (iş planı) ─→ WorkItem ; Activity n─n Activity (bağımlılık)
```

- **Contract**: no, birim, firma (Party), sözleşme / yer teslim / bitiş tarihi, bedel (KDV hariç),
  ek iş toplamı, sözleşme avansı, barter bedeli, özel şartlar; oranlar (teminat, genel gider, KDV,
  tevkifat, damga) varsayılanı proje parametresinden gelir, sözleşmede ezilebilir.
- **Claim**: sözleşme, dönem (ay sonu), hakediş no, brüt; kesintiler (teminat, genel gider, avans
  mahsubu, barter, damga, diğer + açıklama). Her kesinti "hesaplanan" ve isteğe bağlı "elle
  girilen" değer taşır; elle girilen varsa o geçerlidir.
- **Payment**: tarih, firma, tutar (KDV dahil), araç (nakit / havale / çek), dekont no, açıklama.
  Bir ödeme bir veya birden çok hakedişe, siparişe ya da avansa `Allocation` ile dağıtılır.
- **Cheque**: yön (verilen / alınan), banka, no, keşideci, vade, tutar; durum: portföyde →
  verildi / ciro edildi → ödendi, ya da iade / karşılıksız. Her durum değişikliği kayıtlıdır.
- **Request / Quote / PurchaseOrder / Delivery**: satırlı belgeler; her satır proje + gider türü
  (+ isteğe bağlı iş kalemi) taşır.
- **DailyReport**: tarih, hava, ekip ve makine sayıları, yapılan işler, engeller.
  **ProgressEntry**: iş kalemi, miktar veya yüzde. **Photo**: dosya, çekim zamanı, yükleyen,
  konum, iş kalemi, gider türü, etiketler.
- **Activity**: ad, başlangıç / bitiş (planlanan, temel plan, gerçekleşen), süre, bağımlılıklar, ağırlık.
- Her kayıtta `org_id` ve (uygunsa) `project_id`; tüm yazmalar denetim kaydına gider.

## 6. Hesap kuralları (Excel ile birebir; altın test bunlardır)

Hakediş satırı (brüt = B):
```
teminat        = round(B × teminat%, 2)
genel_gider    = round(B × genel_gider%, 2)
avans_mahsubu  = round(B × (sözleşme_avansı / sözleşme_bedeli), 2)
damga          = round(B × damga%, 2)
toplam_kesinti = teminat + genel_gider + avans_mahsubu + barter + damga + diğer
net            = B − toplam_kesinti
kdv            = round(B × kdv%, 2)
tevkifat       = round(kdv × tevkifat%, 2)
ödenecek       = net + kdv − tevkifat
```
Sözleşme özeti:
```
güncel_bedel      = bedel + ek_iş
sözleşmeden_kalan = güncel_bedel − Σ brüt
kalan_avans       = Σ ödeme[Avans] − Σ avans_mahsubu
kalan_barter      = barter_bedeli − Σ barter kesintisi
kalan_borç        = Σ ödenecek − Σ ödeme[Hakediş]
gerçekleşme       = Σ brüt / güncel_bedel
süre_durumu       = bitiş < bugün ve kalan > 0 → SÜRE GEÇTİ; bitiş < bugün → TAMAMLANDI; değilse DEVAM
```
Uyarılar: hakediş > güncel bedel · ödenen avans > sözleşme avansı · mahsup > ödenen avans ·
barter kesintisi > barter bedeli · ödeme dağıtımı > borç · vadesi geçen çek.

Varsayılan oranlar: teminat %5, genel gider %0,5, KDV %20, tevkifat %0, damga binde 9,48.
Para: `Decimal`, 2 hane, ROUND_HALF_UP; kayan nokta kullanılmaz.

Altın test (v2 dosyasındaki toplamlar): sözleşme bedeli 141.829.452,00 · toplam hakediş
54.720.227,30 · teminat 2.739.983,15 · genel gider 273.601,13 · damga 518.747,75 ·
kalan barter 42.293.723,02 · net ödenecek 48.733.132,59.

Proje maliyeti (KDV hariç; nakit akışı KDV dahil ayrıca gösterilir):
```
taahhüt       = Σ güncel sözleşme bedeli + Σ onaylı sipariş
gerçekleşen   = Σ brüt hakediş + Σ teslim alınan sipariş + Σ sözleşmesiz gider
kalan_taahhüt = taahhüt − gerçekleşen
bitiş_tahmini = gerçekleşen + kalan_taahhüt + taahhüde bağlanmamış bütçe
sapma         = bütçe − bitiş_tahmini
```
İlerleme: fiziksel ilerleme = Σ (iş kalemi ağırlığı × tamamlanma %); planlanan eğri iş
planından, gerçekleşen eğri ilerleme girişlerinden üretilir.

## 7. Yetki, kimlik ve işletim

### Yetkilendirme (rol + proje üyeliği)
- Yetki = rol × kapsam. Roller: `viewer`, `editor`, `approver`, `finance`, `purchasing`,
  `site` (şantiye girişi), `admin`. Kapsam: kuruluş geneli veya tek proje (`project_members`).
  Kullanıcı farklı projelerde farklı rol alabilir.
- İzinleri modüller manifestte tanımlar (`contract.claim.write`, `finance.payment.approve`,
  `site.photo.upload` ...); roller izin kümesidir. Denetim servis katmanında tek yerdedir.
- Hassas alanlar (bedel, ödeme tutarı) alan düzeyinde `cost.read` iznine bağlıdır; şantiye
  rolü tutarları görmez.
- Onay limitleri ve görev ayrılığı onay akışında tanımlanır (bölüm 4).

### Kimlik ve SSO
- Yerel giriş: argon2 + JWT çerez + TOTP (SunOwl D-037, D-081 kalıbı).
- Firmada kurumsal hesap altyapısı yok (karar, 8 Aralık 2026); ayrı kimlik sunucusu kurulmaz.
  Kimlik `AuthProvider` arayüzü arkasındadır; OpenID Connect istemcisi Faz 10'da eklenir.

### İşletim: yedek, yükseltme, geri dönüş
- Yedek: `buildowl backup` = pg_dump + dosya deposu manifesti; her yedek geçici veritabanına
  açılıp doğrulanır; günlük zamanlanmış + elle (SunOwl D-083 kalıbı).
- Yükseltme: sürüm etiketli Docker imajı; `upgrade.sh` önce yedek alır, göçleri uygular, sağlık
  denetimi başarısızsa önceki imaja ve yedeğe döner. Geri göç yazılmaz.
- Kurulum yeri: şimdi bulut (tek sanal sunucu, Docker Compose, Caddy ile otomatik TLS), ileride
  firma sunucusu olabilir (karar, 8 Aralık 2026). Sağlayıcıya özgü hizmet kullanılmaz.
- Dosyalar (fotoğraf, ek): S3 uyumlu nesne deposu arayüzü; bulutta sağlayıcının deposu, firma
  sunucusunda MinIO veya disk. Hedef yalnız yapılandırmadan değişir.
- Veri taşınabilirliği: her tablo Excel/CSV olarak dışa aktarılır; v2 Excel biçimi içe ve dışa desteklenir.

## 8. Tasarım sistemi ve kullanıcı deneyimi

Hedef: ilk bakışta profesyonel, günlük kullanımda hızlı. Görsellik tek tek ekranlardan değil,
tutarlılıktan gelir; bu yüzden ekranlardan önce tasarım sistemi yazılır ve onaylanır.

- Temel: Tailwind + tasarım tokenları (renk, tipografi, boşluk, köşe, gölge) + erişilebilir
  bileşen seti (Radix tabanlı, shadcn/ui kalıbı), TanStack Table, ECharts, lucide ikonları.
- Açık ve koyu tema; marka rengi tek tokendan değişir (ürünleşmede kuruluşa özel tema).
- İki yoğunluk: ofis ekranları sıkı tablo düzeninde (çok satır, klavye ile gezinme), şantiye
  ekranları büyük dokunma hedefli ve tek elle kullanılabilir.
- Kabuk: sol modül menüsü, proje seçici, genel arama ve komut paleti (Ctrl+K), bildirimler,
  sağda bağlam paneli (belge geçmişi, yorum, ek).
- Kalıplar: liste → ayrıntı → form akışı her modülde aynıdır; boş durum, yükleniyor iskeleti,
  hata ve geri al bildirimleri standarttır. Para ve tarih biçimi tr-TR.
- Panolar: proje özeti (maliyet, ilerleme, nakit, uyarılar) modüllerin manifestte verdiği
  bileşenlerden oluşur; kullanıcı rolüne göre varsayılan düzen.
- Dil: Türkçe + İngilizce (i18n baştan); metinler koda gömülmez.
- Kabul: Faz 3 / 01 adımında bir "bileşen vitrini" sayfası (tüm bileşenler, iki tema, örnek
  liste ve form) üretilir; ekranlara kullanıcı onayından sonra geçilir.
- Erişilebilirlik: klavye ile tam kullanım, kontrast AA, ekran okuyucu etiketleri.

## 9. Mobil

Karar önerisi: tek kod tabanı. Web uygulaması duyarlı ve PWA olarak yazılır (telefona
kurulabilir, kamera, çevrimdışı kuyruk). Mağaza dağıtımı ve anlık bildirim gerekince aynı kod
Capacitor ile paketlenir (Faz 12). Ayrı yerli uygulama yazılmaz; API baştan mobil eşitlemeye
uygun olduğu için ileride yazılması da engellenmez.

- Çevrimdışı: şantiye ekranları (günlük rapor, ilerleme, fotoğraf) bağlantı yokken kayıt alır;
  kayıtlar cihazda kuyruğa girer, bağlantı gelince `Idempotency-Key` ile gönderilir.
- Fotoğraf: cihazda yaklaşık 2K'ya küçültülür, sabit adlandırma kuralıyla yüklenir; proje,
  yükleyen, çekim zamanı ve gider türü hem veritabanına hem görüntü dosyasının üst verisine
  yazılır (dosya tek başına da çözümlenebilir). Sunucu küçük önizleme üretir.
- Mobilde öncelikli işler: fotoğraf çekme ve etiketleme, günlük rapor, ilerleme girişi,
  onay bekleyen belgeler, proje özeti. Uzun veri girişi (hakediş, sipariş) masaüstünde kalır.

## 10. Yapay zekâ asistanı (raporlama ve yardım)

Amaç: kullanıcı doğal dille sorar ("Kasımda hangi taşerona ne kadar borcumuz var?", "Elektrik
bütçesi neden aştı?", "Bu hafta B blokta ne yapıldı?"), asistan yanıtlar, rapor metni üretir
ve kullanımda yardım eder.

- Asistan veritabanına dokunmaz, SQL yazmaz; yalnız modüllerin manifestte tanımladığı salt
  okunur araçları çağırır. Araçlar soran kullanıcının oturumuyla çalışır.
- Rakamları model üretmez; her rakam hesap çekirdeğinden gelir. Yanıttaki her tutar araç
  çıktısına bağlanır ve ilgili ekrana bağlantı verir.
- Yazma yok: en fazla form taslağı hazırlar, kaydı kullanıcı onaylar.
- Sağlayıcı `LLMProvider` arayüzü arkasındadır; varsayılan Claude Haiku (Claude API, ayrı
  anahtar ve kullanım bazlı ücret). Asistan kapatılabilir; uygulama onsuz eksiksiz çalışır.
- Gizlilik: araç çıktıları model sağlayıcısına gider; kuruluş ayarında aç/kapa ve "firma
  adlarını maskele" seçeneği; sorular denetim kaydına yazılır.
- Maliyet denetimi: kullanıcı ve kuruluş başına günlük sınır; araç çıktıları özet döner.
- Değerlendirme: `evals/assistant/` altında soru → beklenen araç çağrısı ve rakam listesi.

## 11. Teknoloji yığını (öneri — ilk oturumda D-001 olarak onaylanacak)

Python 3.12 + uv, FastAPI, PostgreSQL 16, SQLAlchemy 2 + Alembic, pydantic v2, ruff, pytest,
pyright (core ve calc için strict); web: React + TypeScript + Vite + TanStack Query/Table +
Tailwind (pnpm), PWA; dosya: S3 uyumlu depo; dağıtım: Docker Compose, tek sunucu.

Gerekçe: SunOwl ile aynı oturum düzeni ve araçlar; hesap çekirdeği saf fonksiyon olarak
saniyeler içinde test edilir. Frappe/ERPNext form, yetki ve rapor altyapısını hazır verir;
ancak hakediş, barter ve çek mantığı orada da baştan yazılır, kurulum ve test döngüsü ağırdır,
lisansı (GPL-3.0) ürünleşmeyi kısıtlar. Bu yüzden Frappe'nin kalıpları alınır (bölüm 4, belge
altyapısı), kendisi alınmaz. Resmi muhasebe / stok / bordro gerekirse hazır yazılım BuildOwl'un
yanında çalışır ve API ile bağlanır.

## 12. Fazlar ve adımlar

Her adım tek oturumdur. Faz 4'ten sonra firma sözleşme ve hakedişi gerçek kullanıma alabilir;
Faz 5–9 modülleri birbirinden bağımsızdır ve sırası değiştirilebilir.

| Faz | Adımlar |
| --- | --- |
| 0 Temel | 01-iskelet (depo, CLAUDE.md, STATUS, DECISIONS, setup.sh, CI) · 02-hesap-cekirdegi (bölüm 6 + altın testler) · 03-platform-sema (org, proje, kullanıcı, Party, CostCode, Location, WorkItem, denetim) · 04-modul-kaydi (manifest, olay yolu, `new-module`, MODULE_GUIDE) · 05-contract-sema · 06-excel-ice-aktarma |
| 1 Platform | 01-kimlik-rol (yerel giriş, TOTP, izin, proje üyeliği) · 02-belge-altyapisi (durum, numara, geçmiş, yorum) · 03-dosya-deposu (S3 arayüzü, ek, görüntü önizleme) · 04-onay-akisi · 05-bildirim |
| 2 Contract API | 01-sozlesme · 02-hakedis · 03-ozet (birim özeti, aylık akış, uyarılar; asistan aracı biçiminde) |
| 3 Web temel | 01-tasarim-sistemi (token, bileşen vitrini — kullanıcı onayı) · 02-kabuk (menü, proje seçici, komut paleti, PWA) · 03-liste-form-altyapisi · 04-sozlesmeler · 05-hakedis · 06-ozet-panosu · 07-excel-disa-aktarma |
| 4 Pilot kurulum | 01-kurulum-paketi · 02-yedek-geri-yukleme · 03-yukseltme |
| 5 Finance | 01-odeme-dagitim · 02-cek · 03-nakit-akisi · 04-ekranlar |
| 6 Procurement + Supplier | 01-tedarikci-karti · 02-talep-teklif · 03-siparis-teslim · 04-ekranlar · 05-tedarikci-degerlendirme |
| 7 Cost | 01-butce · 02-sozlesmesiz-gider · 03-proje-maliyet-ozeti · 04-maliyet-panosu |
| 8 Site + mobil | 01-fotograf (yükleme, etiket, galeri) · 02-cevrimdisi-kuyruk · 03-gunluk-rapor · 04-ilerleme-girisi · 05-eksik-is-listesi |
| 9 Schedule + Contract+ | 01-aktiviteler · 02-gantt · 03-planlanan-gerceklesen · 04-is-plani-ice-aktarma (MS Project XML) · 05-ek-is-teminat-iadesi-kesin-hesap |
| 10 Ops+ | 01-sso-oidc · 02-izleme-ve-uyari · 03-firma-sunucusuna-tasima-kilavuzu |
| 11 Assistant | 01-arac-katmani · 02-saglayici-ve-sohbet · 03-aciklama-ve-rapor · 04-degerlendirme-seti |
| 12 Mobil paket | 01-capacitor · 02-anlik-bildirim · 03-magaza-dagitimi |

Adım dosyaları `docs/steps/<faz>/<NN>-*.md` altındadır; Faz 0 / 01-iskelet adımında yalnız
Faz 0–1 adım dosyaları yazılır, sonraki fazlarınki o faza gelince yazılır (token disiplini).

## 13. Açık kararlar (ilk oturumda sor)

1. Yığın: bölüm 11'deki öneri onaylanıyor mu?
2. Lisans ve görünürlük: özel depo; ürünleşme hedefi varsa lisans seçimi (kapalı / AGPL-3.0).
3. Ad: `buildowl` (öneri); yedekler `craneowl`, `yapiowl`.
4. Tek firma içi kullanım mı, baştan çok kiracılı ürün mü (`org_id` her durumda tutulur)?
5. Faz 5–9 modül sırası: öneri finance → procurement → cost → site → schedule. Şantiye
   fotoğrafı daha acilse Faz 8 öne alınabilir.
6. Fatura girişi: BuildOwl'a fatura girilecek mi, yoksa gerçekleşen yalnız hakediş, sipariş
   teslimi ve sözleşmesiz giderden mi oluşacak (öneri: ikincisi)?
7. Firmanın muhasebe programı hangisi; veri alışverişi istenecek mi?
8. Mobil: PWA + sonra Capacitor önerisi onaylanıyor mu?
9. Bulut sunucu ve dosya deposu sağlayıcısı, bölge (maliyet kararı; Faz 4'te).
10. Asistan için Claude API hesabı ve aylık harcama sınırı (Faz 11'de).
