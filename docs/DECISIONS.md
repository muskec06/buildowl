# Kalıcı kararlar

Her oturum okur. Tek satır: `D-NNN | tarih | adım | karar | gerekçe`.
Değişen karar silinmez, sonuna "→ D-MMM ile değişti" eklenir.
Değişmiş kararlar docs/history/decisions-archive.md dosyasındadır.

| No | Tarih | Adım | Karar | Gerekçe |
| --- | --- | --- | --- | --- |
| D-001 | 2026-12-08 | planlama | Yığın önerisi: Python 3.12/uv, FastAPI, PostgreSQL 16, SQLAlchemy 2 + Alembic; React/TS/Vite/Tailwind, PWA; Docker Compose → D-013 ile onaylandı | SunOwl ile aynı araç ve oturum düzeni |
| D-002 | 2026-12-08 | planlama | Frappe/ERPNext kullanılmaz; belge durumu, numara, onay, liste/form kalıpları core'da bir kez yazılır | Özel hesap mantığı orada da yazılır; kurulum ağır; lisans ürünleşmeyi kısıtlar |
| D-003 | 2026-12-08 | planlama | Modüler monolit: core + calc + modules/<ad>; modüller manifest ile kaydolur, olaylarla haberleşir | Yeni modül çekirdeğe dokunmadan eklenir; tek dağıtım |
| D-004 | 2026-12-08 | planlama | Ortak boyutlar core'da: Party, CostCode, Location, WorkItem | Şantiye, iş planı, maliyet birlikte raporlanır |
| D-005 | 2026-12-08 | planlama | Ödeme her zaman ayrı kayıt; hakediş/sipariş/avansa Allocation ile dağıtılır; çek ödemenin aracıdır | Sonradan eklemesi en pahalı yapı |
| D-006 | 2026-12-08 | planlama | Para Decimal, 2 hane, ROUND_HALF_UP; tüm tutarlar calc'tan; v2 Excel toplamları altın test | Excel ile birebir doğruluk |
| D-007 | 2026-12-08 | planlama | Kimlik: yerel giriş + TOTP, AuthProvider arayüzü; OIDC Faz 10 | Firmada kurumsal hesap altyapısı yok |
| D-008 | 2026-12-08 | planlama | Kurulum: bulutta tek sunucu, sağlayıcıya özgü hizmet yok; dosyalar S3 uyumlu arayüz | İleride firma sunucusuna taşınabilir |
| D-009 | 2026-12-08 | planlama | Mobil önerisi: duyarlı web + PWA + çevrimdışı kuyruk; mağaza paketi Capacitor ile Faz 12 → D-020 ile onaylandı | Tek kod tabanı |
| D-010 | 2026-12-08 | planlama | Ekranlardan önce tasarım sistemi ve bileşen vitrini; kullanıcı onayından sonra ekranlar | Tutarlı ve profesyonel arayüz |
| D-011 | 2026-12-08 | planlama | Asistan salt okunur; rakam üretmez, manifestteki araçları kullanıcının oturumuyla çağırır; LLMProvider arayüzü | Doğruluk, yetki, sağlayıcı bağımsızlığı |
| D-012 | 2026-12-08 | planlama | Muhasebe (resmi defter, e-fatura), stok, bordro kapsam dışı; gerekirse dış yazılımla API/dosya | Kapsamı sınırlamak |
| D-013 | 2026-12-08 | 01-iskelet | D-001 yığını kullanıcı tarafından onaylandı (değişiklik yok) | Bölüm 13 / 1 |
| D-014 | 2026-12-08 | 01-iskelet | Depo özel; lisans kapalı/tescilli (tüm hakları saklı, LICENSE dosyası) | Ürünleşmede ticari esneklik |
| D-015 | 2026-12-08 | 01-iskelet | Ad `buildowl` (paket, CLI, depo) | Mevcut depo ve belgelerle uyumlu |
| D-016 | 2026-12-08 | 01-iskelet | Önce tek firma kurulumu; çok kiracıya hazır: her kayıtta org_id, servis katmanında org kapsamı | Pilot hızlı; SaaS'a geçiş göç gerektirmez |
| D-017 | 2026-12-08 | 01-iskelet | Faz 5–9 sırası: finance → procurement → cost → site → schedule | Ödeme/çek takibi firmada en acil ihtiyaç |
| D-018 | 2026-12-08 | 01-iskelet | Fatura girilmez; gerçekleşen = hakediş + sipariş teslimi + sözleşmesiz gider | Fatura muhasebede kalır (D-012) |
| D-019 | 2026-12-08 | 01-iskelet | Muhasebe programı ile veri alışverişi şimdilik yok; gerekirse Excel/CSV dışa aktarma; program sonra sorulur | Firma henüz karar vermedi |
| D-020 | 2026-12-08 | 01-iskelet | D-009 mobil yaklaşımı onaylandı: duyarlı web + PWA + çevrimdışı kuyruk, Capacitor Faz 12 | Tek kod tabanı |
| D-021 | 2026-12-08 | 01-iskelet | Bulut sağlayıcı/bölge Faz 4 başında, asistan API hesabı ve aylık sınırı Faz 11 başında sorulur | Maliyet kararları ilgili faza ertelendi |
| D-022 | 2026-12-08 | 02-hesap-cekirdegi | Altın test girdileri test anında examples/v2 xlsx'ten okunur (tests/golden/v2_workbook.py); satır verisi repoya kopyalanmaz, yalnız bölüm 6 toplamları testte | Adım dosyasındaki "anonim satırlar" yerine; gerçek veri kopyalanmaz kuralına tam uyum |
| D-024 | 2026-12-08 | 02-hesap-cekirdegi | calc uyarıları kod listesi döner (tümü, Excel sırasıyla); metin i18n'den | Excel yalnız ilk uyarıyı gösteriyor; arayüz metni koda gömülmez |
| D-025 | 2026-12-08 | 03-platform-sema | Core tabloları `core_` önekli; birincil anahtar UUID (uuid4); org kapsamlı tablolar `OrgScoped` tabanından (id, org_id, created_at/updated_at UTC) | Modül önek kuralıyla tutarlı; çok kiracıya hazır (D-016) |
| D-026 | 2026-12-08 | 03-platform-sema | Denetim: SQLAlchemy after_flush dinleyicisi her insert/update/delete'i aynı işlemde core_audit_log'a yazar (fark JSON); kullanıcı `acting_as` bağlam değişkeninden; tablo DB tetikleyicisiyle yalnız eklemeli | "Her yazma denetime" kuralı tek yerde, unutulamaz |
| D-027 | 2026-12-08 | 03-platform-sema | Varsayılan oranlar core_parameter'da `rate.*` anahtarlı metin (Decimal); project_id NULL = kuruluş, dolu = proje ezmesi; değerler calc sabitlerinden | Kayan nokta yok; çekirdekte modül adı yok |
| D-028 | 2026-12-08 | 03-platform-sema | Birimler (İnşaat/Mekanik/Elektrik) CostCode ağacının kökleri (INS/MEK/ELK) | Excel'deki "birim" ile gider türü aynı boyut |
| D-029 | 2026-12-08 | 03-platform-sema | Kullanıcı e-postası küresel tekil (büyük/küçük harf duyarsız) | Girişte kuruluş seçtirmeden oturum |
| D-030 | 2026-12-08 | 03-platform-sema | DB testleri `db` işaretli, `<db>_test` veritabanında, her test geri alınır; PostgreSQL yoksa yerelde atlanır, CI'da (BUILDOWL_REQUIRE_DB=1) hata | CI'da sessiz atlamayı önlemek |
| D-031 | 2026-12-08 | 04-modul-kaydi | Manifest dataclass (core/registry.py); keşif `buildowl.modules.*.manifest.MANIFEST`; işleyiciler "paket.modul:fonksiyon" metni olarak, tembel çözülür | Manifest içe aktarımı hafif; döngüsel import yok |
| D-032 | 2026-12-08 | 04-modul-kaydi | Varsayılan rol yetkileri manifestteki `Permission(roles=...)`'dan; tohum rollere yazar | Çekirdekte modül adı geçmez |
| D-033 | 2026-12-08 | 04-modul-kaydi | Modül aç/kapa core_org_module tablosunda; tohum kayıtlı modülleri açık ekler; kapalı modülün menüsü, aracı ve olay işleyicisi çalışmaz | Kuruluş bazında modül |
| D-034 | 2026-12-08 | 04-modul-kaydi | Olay yolu süreç içi ve eşzamanlı: işleyiciler yayınlayanın oturum/işleminde sırayla çalışır | Tutarlılık; dış kuyruk gereksiz (tek sunucu) |
| D-035 | 2026-12-08 | 04-modul-kaydi | Sınır testi import-linter yerine core/boundaries.py (AST, `buildowl check-boundaries`) | Bağımlılık yok, modül listesi dinamik |
| D-036 | 2026-12-08 | 05-contract-sema | Yetki tek yerde: core/context.py `ServiceContext` (kuruluş + proje izinleri) ve `require()`; başka kuruluşun kaydı NotFound döner | Faz 1 girişi bu bağlamı doldurur; varlık sızdırmaz |
| D-037 | 2026-12-08 | 05-contract-sema | Hakediş kaydı elle girilen değerleri (`*_manual`) ve calc sonuçlarını kayıt anında birlikte saklar; özet saklı sonuçlardan calc ile | Geçmiş tutarlar oran değişiminden etkilenmez; elle değer izlenir |
| D-038 | 2026-12-08 | 05-contract-sema | Oran önceliği: sözleşme → proje parametresi → kuruluş parametresi → calc varsayılanı; avans mahsup oranı = avans / sözleşme bedeli | PROJECT.md bölüm 5–6, Excel ile aynı |
| D-039 | 2026-12-08 | 05-contract-sema | Contract olayları `contract.created`, `claim.recorded`; yük tutarları metin (Decimal) | Kayan nokta yok; finance/cost dinleyecek |
| D-040 | 2026-12-08 | 05-contract-sema | Özetteki ödemeler çağırandan gelir (finance Faz 5'e kadar boş) | Contract finance tablosuna dokunmaz |
| D-041 | 2026-12-08 | 05-contract-sema | Pydantic girişleri float'ı reddeder; para 2 hane, ≥ 0; oran 0–1 | Rakam doğruluğu |
| D-042 | 2026-12-09 | 06-excel-ice-aktarma | D-023 düzeltmesi: Excel'in "diğer kesintiler (damga dahil)" sütunu da damga + diğer kesintiyi topluyor (formül önce kesik okunmuştu); calc Excel ile aynı | İki örnek dosyada doğrulandı |
| D-043 | 2026-12-09 | 06-excel-ice-aktarma | İçe aktarma: sütunlar başlık metninden (contract/xlsx_import.py `COLUMNS` tek tablo); formül sütunundaki sabit değer = elle girilen; dosyanın PARAMETRELER oranları proje parametresi olur | Sayfa düzeni koda gömülmez; Excel davranışıyla aynı |
| D-044 | 2026-12-09 | 06-excel-ice-aktarma | Tekrar içe aktarma anahtarı: sözleşme (proje, sıra no); hakediş (sözleşme, dönem, hakediş no) — no yoksa (dönem, brüt). Var olan kayıt değiştirilmez, fark "conflict" olarak raporlanır; doğrulama başarısızsa CLI geri alır | Çift kayıt yok; onaylı belge değiştirilmez kuralına uyum |
| D-045 | 2026-12-09 | 06-excel-ice-aktarma | Firma eşleme Türkçe büyük harfe normalize adla; bilinmeyen birim yeni kök CostCode olur | "Mekanik"/"MEKANİK" aynı kayıt |
| D-046 | 2026-12-09 | 06-excel-ice-aktarma | Ödenen avans (basit dosya) ve ÖDEME GİRİŞİ Faz 5'te finance ile içe aktarılır; doğrulama ödeme sütunlarını atlar | Contract finance tablosuna dokunmaz (D-040) |
| D-047 | 2026-12-09 | 01-kimlik-rol | Oturum: argon2id parola + JWT (HS256, 12 saat) HttpOnly, Secure, SameSite=Lax çerezde; iptal `token_version` ile (çıkış-her-yerden, parola değişimi); BUILDOWL_SECRET_KEY üretimde zorunlu, geliştirmede süreç başına rastgele | Sunucu tarafı oturum tablosu gerekmez; tek sunucu |
| D-048 | 2026-12-09 | 01-kimlik-rol | TOTP kullanıcı bazında isteğe bağlı, girişte aynı istekte kod; ±1 adım tolerans; 5 hatalı denemede 15 dk kilit; API hataları metin değil kod döner | Basit akış; i18n arayüzde |
| D-049 | 2026-12-09 | 01-kimlik-rol | Tutar görme izni `core.amounts.read` (PROJECT.md'deki `cost.read` yerine; cost bir modül); çekirdek izinleri `CORE_PERMISSIONS`; pydantic alanında `AMOUNT` işareti olan tutarlar izinsizse None | Çekirdek izni modüle bağlanmaz; maskeleme tek yerde |
| D-050 | 2026-12-09 | 01-kimlik-rol | `load_context` rol/proje üyeliğinden ServiceContext kurar; kapalı modülün izinleri düşer; `require` core/context.py'de kalır | Tek denetim noktası |
| D-051 | 2026-12-09 | 01-kimlik-rol | `info={"secret": True}` sütunlar denetim kaydında "***"; giriş/çıkış/başarısız giriş `record_event` ile açık kayıt | Denetimde parola/TOTP sırrı tutulmaz |
| D-052 | 2026-12-09 | 01-kimlik-rol | TOTP sırrı veritabanında düz base32 (disk/yedek şifrelemesi Faz 4 kurulumunda ele alınır) | Ek anahtar yönetimi şimdilik gereksiz; risk raporda |
| D-053 | 2026-12-09 | 02-belge-altyapisi | Belge başlığı tek tablo core_document (doc_type + entity_id ile modül satırına 1-1): durum, numara, etiket, gönderen/onaylayan/iptal eden; modül tabloları durum taşımaz | Bir kez yazılır, tüm modüller aynı |
| D-054 | 2026-12-09 | 02-belge-altyapisi | Durumlar taslak → onayda → onaylı; onayda → taslak (geri gönder, gerekçe); iptal taslak/onayda/onaylıdan (onaylıda onay izni + gerekçe zorunlu), iptal son durum; düzeltme = iptal + yeni taslak + "replaces" bağlantısı | PROJECT.md bölüm 4 |
| D-055 | 2026-12-09 | 02-belge-altyapisi | Yalnız taslak gövdesi değişir: onayda/onaylı/iptal belgenin modül satırı güncellenemez/silinemez (before_flush koruması, DocumentType.table) | Kural servis atlanarak da çiğnenemez |
| D-056 | 2026-12-09 | 02-belge-altyapisi | Numara ilk gönderimde verilir, yeniden gönderimde korunur; seri kuruluş + önek + yıl (kuruluş saat diliminde), INSERT…ON CONFLICT ile atomik; biçim ÖNEK-YYYY-NNNN | Taslak silinince boşluk olmaz; çakışma olmaz |
| D-057 | 2026-12-09 | 02-belge-altyapisi | Belge geçmişi ayrı tablo değil, denetim kaydından (belge + gövde satırı alan farkları) | Tek kaynak |
| D-058 | 2026-12-09 | 02-belge-altyapisi | Belge olayları `<tür>.submitted/approved/returned/cancelled` otomatik yayınlanır; tür izinleri manifestte açık veya `<tür>.write/.approve`; `contract.approve` eklendi | Manifest tek kaynak |
| D-060 | 2026-12-09 | 03-dosya-deposu | Dosyalar içerik adresli saklanır (`{org}/{sha[:2]}/{sha}`); aynı hedefe aynı sha256 yeniden yüklenirse mevcut ek döner; bayt, son referans silinip işlem commit edilince arka planda silinir | Tekrar yok, yarım işlemde veri kaybı yok |
| D-061 | 2026-12-09 | 03-dosya-deposu | Belge eki hakları belgeyi izler (okuma = belge okuma, yükleme = belge yazma); ek her durumda eklenebilir, yalnız taslakta silinebilir; belgesiz proje dosyaları `core.files.read/write` ister | Onaylı belgenin kanıtı silinmez |
| D-062 | 2026-12-09 | 03-dosya-deposu | Kabul edilen türler sihirli baytla doğrulanır: pdf, jpeg, png, webp, xlsx, docx, csv, txt; uzantı içerikle uyuşmalı; üst sınır 25 MB (`BUILDOWL_MAX_UPLOAD_MB`); HEIC Faz 8'e | Yürütülebilir dosya ve sahte uzantı engeli |
| D-063 | 2026-12-09 | 03-dosya-deposu | Fotoğraf: EXIF yönü düzeltilir, 400 px JPEG küçük resim; çekim zamanı ofsetsizse org saat diliminde okunup UTC'ye çevrilir; GPS 6 haneli Decimal | Saha fotoğrafı tarih/konum kanıtı |
| D-064 | 2026-12-09 | 03-dosya-deposu | Depo `BUILDOWL_STORAGE=local|s3|memory` (varsayılan local, `data/files`); S3 kimliği yalnız AWS_* ortam değişkenlerinden; S3'te indirme süreli imzalı URL (307) | Gizli bilgi repoya girmez; sunucu bant genişliği |
| D-065 | 2026-12-09 | 04-onay-akisi | Onay kuralı = belge türü + sıra + rol + tutar aralığı (`alt < tutar <= üst`, boş = sınırsız); aynı sıradaki roller tek adımdır (biri yeter); adımlar gönderimde kurallardan planlanır, sonraki kural değişikliği bekleyen belgeyi etkilemez; kural yoksa tek adım: türün onay izni | Limit "X'e kadar" anlamında; işlemdeki belge kararlı |
| D-066 | 2026-12-09 | 04-onay-akisi | Onay tutarı: hakedişte brüt hakediş tutarı (KDV hariç, calc), sözleşmede sözleşme bedeli; gönderimde `core_document.amount`'a yazılır; tutar sınırlı kuralı olan türde tutarsız gönderim reddedilir | Limitler iş hacmine göre; sessiz atlama yok |
| D-067 | 2026-12-09 | 04-onay-akisi | Görev ayrılığı: hazırlayan (oluşturan/gönderen) ve aynı turda adım onaylamış kişi karar veremez; onay adlı kullanıcı ister; ret gerekçesi zorunlu, turu kapatır, yeniden gönderim yeni tur açar | hazırlayan ≠ onaylayan; ödeyen kuralı finance'te `participants()` ile |
| D-068 | 2026-12-09 | 04-onay-akisi | Onaylayan hem adımın rolünü (org geneli veya projede) hem türün onay iznini taşımalı; ara onaylar olay yayınlamaz, yalnız son onay `<tür>.approved` | Rol kural, izin yetki denetimi; modüller yarım onaya tepki vermez |
| D-069 | 2026-12-09 | 04-onay-akisi | Kuralları `core.approvals.manage` (admin) yönetir; tür bazında tüm kurallar birlikte değiştirilir; bilinmeyen rol/tür reddedilir | Basit, denetlenebilir |
| D-070 | 2026-12-09 | 04-onay-akisi | Excel geçmişi `import-xlsx --approve` ile onaylı kaydedilir (`documents.import_approved`: onay izni gerekir, akış ve olay yok, not "imported from Excel"); varsayılan taslak | Geçmiş hakediş zaten ödenmiş; finance mükerrer borç açmaz |
| D-071 | 2026-12-09 | 05-bildirim | Ara onay sonrası çekirdek `core.approval.step_ready` olayı yayınlar (modüllere değil, bildirim için); olay yolu `*.<sonek>` joker aboneliği yalnız çekirdek için | Sonraki adım onaylayıcısı haberdar olur; D-068 korunur |
| D-072 | 2026-12-09 | 05-bildirim | Bildirim türleri: approval.pending (adımı onaylayabilecek kullanıcılar), document.approved / document.returned (hazırlayan, işlemi yapan hariç); metin = i18n anahtarı `notification.<tür>` + params; sunucu kataloğu core/i18n (tr, en) | Arayüz metni kodda değil; e-posta kanalı aynı kataloğu kullanır |
| D-073 | 2026-12-09 | 05-bildirim | Kanal arayüzü `NotificationChannel` (uygulama içi = core_notification satırı); tercih kullanıcı × tür × kanal, satır yoksa açık; e-posta/anlık bildirim sonra (SMTP hesabı dış hizmet kararı) | Kanal eklemeye açık, şimdilik dış hizmet yok |
| D-074 | 2026-12-09 | 05-bildirim | Bildirim listesi `updated_at` azalan, imleç = (updated_at, id) base64; `updated_after` değişenleri (okundu dahil) döndürür; sayfa en çok 100 | Mobil eşitleme ve okundu senkronu tek uçtan |
| D-075 | 2026-12-09 | faz-2/01-sozlesme | Modül uçları manifestteki `router` ile bağlanır, kapalı modülde 404 `module_disabled`; onay/ret/iptal/yorum/geçmiş/bekleyen onaylar ortak `/api/v1/documents`, `/api/v1/approvals/pending` uçlarında | Çekirdekte modül adı yok; belge eylemleri tek yerde |
| D-076 | 2026-12-09 | faz-2/01-sozlesme | Sözleşme düzeltmesi: yeni numara verilmezse `<no>/R<n>`; canlı (iptal olmayan) hakedişi olan sözleşme düzeltilemez (409) — ek iş/fark Faz 9'da | Numara projede tekil; hakedişlerin taşınması ayrı iş |
| D-077 | 2026-12-09 | faz-2/01-sozlesme | Hatalar domain istisnasından koda eşlenir (`core/api/common.ERRORS`); `Idempotency-Key` kullanıcı başına saklanır, aynı anahtar farklı gövdeyle 422, tekrar `Idempotent-Replay: true` ile aynı yanıt | Çevrimdışı kuyruk güvenle yeniden gönderir |
| D-078 | 2026-12-09 | faz-2/01-sozlesme | Liste sırası ve `updated_after` = max(kayıt, belge) değişim zamanı; imleç (changed_at, id); sayfa en çok 200; tutar izni olmayan geçmişte değerler `***` | Durum değişikliği de eşitlemeye girer; maskeleme her uçta |
