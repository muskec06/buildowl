# BuildOwl — Claude Code kuralları

BuildOwl, inşaat firmaları için modüler bir proje yönetim platformu: ortak çekirdek (kimlik,
yetki, proje, belge, dosya, onay) + bağımsız modüller (contract, finance, procurement,
supplier, cost, site, schedule, assistant). İlk kullanıcı: bir inşaat firması; ilk sürüm
Excel'deki "Sözleşme ve Hakediş Takip Listesi"nin yerini alır. Hedef: ürünleştirmek.
Ayrıntı: docs/PROJECT.md (baştan sona okunmaz, bkz. aşağı).

## Temel kurallar
- Rakam doğruluğu (en önemli kural): her tutar `buildowl/calc` içindeki saf fonksiyonlardan
  gelir. Para `Decimal`, 2 hane, ROUND_HALF_UP; kayan nokta yok. Hesap kuralı değişikliği
  altın testleri (examples/Sozlesme_Takip_Listesi_v2.xlsx toplamları) geçmeden girmez.
- Modül sınırı: modül yalnız `core` ve `calc`'a bağımlıdır. Başka modülün tablosuna veya iç
  koduna dokunmaz; `service` arayüzünü çağırır veya olayını dinler. Çekirdekte modül adı
  geçen koşul yazılmaz; her şey manifestten okunur (PROJECT.md bölüm 4).
- Her kayıtta `org_id`, uygunsa `project_id`. Her yazma denetim kaydına gider.
- Yetki denetimi servis katmanında tek yerde: izin + proje kapsamı.
- Onaylı belge değiştirilmez; düzeltme = iptal + yeni belge.
- Zaman damgaları UTC ve timezone-aware; arayüzde Europe/Istanbul, biçim tr-TR.
- Arayüz metni koda gömülmez (i18n: Türkçe + İngilizce). Ekranlar yalnız `apps/web/src/design`
  bileşenlerini kullanır; modül içinde özel stil yazılmaz.
- Muhasebe programı değildir: resmi defter, e-fatura, stok, bordro kapsam dışı.
- examples/ altındaki v2 dosyası gerçek firma verisidir: depo özel kalır, bu veriler
  dokümana, teste (toplamlar dışında) veya dış servise kopyalanmaz. data/ commit edilmez.
  Gizli bilgiler (.env, API anahtarı) repoya girmez.

## Araçlar (D-001 ile onaylanacak)
- Python 3.12, uv, tek paket `buildowl/` (core, calc, modules/<ad>), ruff, pytest, pydantic v2;
  pyright strict: buildowl/core, buildowl/calc
- PostgreSQL 16, SQLAlchemy 2 (async) + Alembic, FastAPI
- Web: React + TypeScript + Vite, TanStack Query/Table, ECharts, Tailwind (apps/web, pnpm); PWA
- Dosya: S3 uyumlu depo arayüzü. Dağıtım: Docker Compose (tek sunucu)

## Komutlar (Faz 0 / 01-iskelet'te kurulur)
- bash scripts/setup.sh   (konteyner geçici: HER oturumun başında; uv sync + yerel PostgreSQL)
- uv run pytest -q -m "not slow" ; uv run ruff check --quiet ; uv run pyright
- uv run buildowl migrate ; uv run buildowl seed   (Alembic göçü; tohum veri, tekrar çalıştırılabilir)
- uv run buildowl create-user --email <e> --name <ad> ; uv run buildowl api   (FastAPI; yerelde BUILDOWL_COOKIE_SECURE=0)
- uv run buildowl import-xlsx examples/Sozlesme_Takip_Listesi_v2.xlsx
- uv run buildowl demo   (boş kuruluşa kurgusal proje; docs/KILAVUZ.md)
- uv run buildowl new-module <ad>  (modül iskeleti)
- python3 scripts/progress.py      (ilerleme özeti; rapor için ham veri)
- cd apps/web && pnpm install && pnpm typecheck && pnpm lint && pnpm test   (web; çıktı dosyaya)
- cd apps/web && pnpm dev   (vitrin/uygulama; /api → 127.0.0.1:8000)
- bash scripts/e2e.sh   (uçtan uca, Playwright) ; ADMIN_EMAIL=<e> bash deploy/install.sh   (sunucu kurulumu, docs/KURULUM.md)
- uv run buildowl remind --any-hour   (vade ve süre hatırlatmaları; sunucuda saatte bir çalışır)
- uv run buildowl approval-rules <toml> --dry-run   (onay kuralları dosyadan)
- uv run python scripts/volume.py   (büyük kurgusal veride bütün GET uçlarının süresi ve sorgu sayısı)
- uv run python scripts/load.py --users 50 --workers 2   (volume.py verisinde eşzamanlı kullanıcı)
- bash scripts/screens.sh   (volume.py verisinde bütün ekranlar gerçek tarayıcıda: süre, donma, taşma, daralma)
- uv run python scripts/audit_packages.py   (paketlerde bilinen açıklar; istisnalar scripts/accepted_vulnerabilities.toml)
- cd apps/mobile && pnpm install && pnpm test   (mobil kabuk; paket: docs/MOBIL.md)

## Oturum düzeni

### Okuma sırası (yalnızca bunlar)
1. docs/STATUS.md — sıradaki adım ve son devir notları
2. docs/DECISIONS.md — kalıcı kararlar
3. docs/steps/<faz>/<NN>-*.md — adımın tanımı
4. Devir notunda adı geçen kod dosyaları ve dokunacağın dosyalar
docs/PROJECT.md'yi baştan sona okuma; adım dosyasının gösterdiği bölümü grep ile oku.
Excel dosyalarını açıp dökme; gerekiyorsa sayım/özet çıkaran kısa komut kullan. Tüm repoyu tarama.

### Tek adım
- Her oturum TEK adım yapar. Adım dosyasındaki "Kapsam dışı"na dokunma.
- Adım bir oturuma sığmayacak kadar büyükse adım dosyasını NNa/NNb diye böl,
  STATUS'a ekle, yalnızca NNa'yı yap.
- Belirsizlikte en makul seçimi yap, devir notuna yaz, devam et. Kalıcı
  etkisi olan seçimi DECISIONS.md'ye ekle.
- Ürün, maliyet veya dış hizmet (hesap, ücretli API, lisans, sunucu) kararı gereken yerde dur ve sor.

### Token disiplini
- Dosyaları hedefli oku (grep, satır aralığı); aynı dosyayı tekrar okuma.
- `pytest -q`, `ruff check --quiet`; uzun log'ları dosyaya yaz, yalnızca son
  satırlarına veya hatalara bak (runbrief varsa onunla çalıştır).
- Büyük dosyaları (xlsx, lock dosyaları, build çıktısı) okuma.
- Web build/test çıktısını da dosyaya yaz; yalnızca hataları oku.
- Kullanıcıya son mesaj en fazla 10 satır: ne yapıldı, test durumu, commit
  hash'i, sıradaki adım. Kod veya dosya içeriği tekrar etme.

### main her zaman yeşil
- main'e yalnızca testler ve ruff (web adımlarında tsc + vitest) temizken push edilir. PR açılmaz.
- Adım bitince: test + lint → commit → `git push origin main`.

### Yarım kalan adım
Bağlam dolmak üzereyse veya çözülemeyen bir sorun varsa durmadan önce:
- Testler yeşilse: commit + push main; adımı STATUS'ta "yarım" yap.
- Testler kırmızıysa: `wip/<adım-adı>` branch'ine commit + push; main'de
  yalnızca STATUS'u güncelle ("yarım, kod wip/<adım-adı>'nda").
- Her iki durumda devir notuna "Kalan" listesini yaz.

### Devir notu (her adım sonunda, STATUS.md'ye, en fazla 8 satır)
```
### <adım-adı> — tamam|yarım (<commit-hash>)
- Ne var: <dosya/modül> (<önemli fonksiyon/sınıf>), ...
- Sonraki adımın kullanacağı: <arayüz/imza>
- Çalıştır: <tek komut>
- Karar: <varsa; kalıcıysa DECISIONS.md'ye de>
- Açık/sorun: <varsa>
- Kalan: <yalnızca yarım adımda>
```

### STATUS.md bakımı (büyümeyi sınırla)
- STATUS.md'de yalnızca mevcut fazın tablosu, SON 3 devir notu ve "Denenip alınmayanlar"
  (en fazla 5 satır: işe yaramayan yaklaşım + neden) durur.
- Eski devir notları docs/history/<faz>.md'ye taşınır; faz bitince tablosu da.
- Faz bitince sonraki fazın adım dosyaları PROJECT.md bölüm 12'den yazılır (ayrı adım değil,
  fazın son adımının parçası).

### DECISIONS.md
- Her karar tek satır: `D-NNN | tarih | adım | karar | gerekçe (kısa)`.
- Karar değişirse eski satır silinmez; "→ D-MMM ile değişti" eklenir.
- 60 satırı geçerse değişmiş kararları docs/history/decisions-archive.md'ye taşı.

### Raporlama
- Her faz sonunda (zorunlu), her 4 tamamlanan adımda bir veya kullanıcı "rapor" isterse.
- docs/reports/YYYY-MM-DD-<faz>-<ara|faz-sonu>.md, en fazla 40 satır, Türkçe,
  docs/reports/TEMPLATE.md formatında. Rapor tetiklendiği adımın push'una girer.

### Dil
- Kod, kod yorumları ve commit mesajları İngilizce; arayüz metinleri Türkçe (i18n ile
  İngilizce de); STATUS, devir notları, kararlar ve raporlar Türkçe.

## Mevcut faz
Plandaki fazlar, Faz 13 (sağlamlaştırma), Faz 14 (sunucusuz prova), Faz 15 (büyük veri), Faz 16 (erişim ve yük), Faz 17 (arayüz kalitesi), Faz 18 (telefon ve uzun liste), Faz 19 (yönetim ekranları), Faz 20 (günlük kullanım ve ürünleşme) ve Faz 21 (pilot öncesi eksikler, 2026-12-23) tamam. Sıradaki: pilot kurulum (kullanıcı bilgisi bekliyor). Denemeler yerelde veya GitHub Actions'ta yapılır (`rehearsal`, `mobile-devices` iş akışları); sunucu ve hesaplar en son istenir. Kullanıcı bilgisi bekleyenler: pilot sunucu, alan adı, SMTP, onay limitleri, uzak yedek hedefi, kimlik sağlayıcı (SSO Keycloak, e-posta deneme SMTP sunucusuyla doğrulandı); mağaza hesapları veya firma içi dağıtım, Firebase/APNs, Android imza anahtarı; Claude API anahtarı ve aylık harcama sınırı (`assistant-eval --provider claude`); bileşen vitrini onayı (D-085). Yeni iş istenirse önce adım dosyası (docs/steps/) yazılıp STATUS tablosuna eklenir.
