# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-5/01-odeme-dagitim (pilot kurulum için kullanıcıdan bekleniyor: sunucu/alan adı, SMTP, pilot onay limitleri, uzak yedek hedefi; vitrin onayı D-085)
**Rapor sayacı:** 0/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-09-faz-4-faz-sonu.md
**Tamamlanan fazlar:** Faz 0, Faz 1, Faz 2, Faz 3, Faz 4 (2026-12-09)

## Fazlar

| Faz | Ad | Adım | Durum |
| --- | --- | --- | --- |
| 0 | Temel | 6 | tamam |
| 1 | Platform | 5 | tamam |
| 2 | Contract API | 3 | tamam |
| 3 | Web temel | 11 | tamam |
| 4 | Pilot kurulum | 3 | tamam |
| 5 | Finance | 4 | aktif |
| 6 | Procurement + Supplier | 5 | bekliyor |
| 7 | Cost | 4 | bekliyor |
| 8 | Site + mobil | 5 | bekliyor |
| 9 | Schedule + Contract+ | 5 | bekliyor |
| 10 | Ops+ | 3 | bekliyor |
| 11 | Assistant | 4 | bekliyor |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 5 — Finance

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-odeme-dagitim | steps/faz-5/01-odeme-dagitim.md | bekliyor |
| 02-cek | steps/faz-5/02-cek.md | bekliyor |
| 03-nakit-akisi | steps/faz-5/03-nakit-akisi.md | bekliyor |
| 04-ekranlar | steps/faz-5/04-ekranlar.md | bekliyor |

## Devir notları (son 3)

### 03-yukseltme — tamam (f209f53)
- Ne var: `deploy/upgrade.sh <sürüm>` (yedek → imaj → migrate → başlat → sağlık sürümü; başarısızsa boş veritabanına yedekten dönüş + eski imaj), `config.version()` → `/api/v1/health`; api servisinde `/backups`; docs/releases/TEMPLATE.md (+ duyuru metni); KURULUM yükseltme bölümü; Faz 5 adım dosyaları
- Sonraki adımın kullanacağı: `uv run buildowl new-module finance`; calc `Payment`/`PaymentKind`; contract/summary.py ödemeler boş (finance bağlanacak)
- Çalıştır: uv run pytest -q tests/test_upgrade.py
- Karar: D-102
- Açık/sorun: yerelde gerçek imajlarla denendi (1.0.0→1.1.0 tamam; bilinçli bozuk 1.2.0 → 0012 göçü geri alındı, 1.1.0'a dönüldü); imajdaki PGDG apt adımı burada derlenemedi (CI `image` işi doğrular)

### 02-yedek-geri-yukleme — tamam (6608645)
- Ne var: core `backup.py` (`create_backup`, `restore_backup`, `fingerprints`, `prune`, `read_manifest`, `BackupError`), CLI `backup --dir --keep --no-files`, `restore <klasör>`; api imajında postgresql-client; compose `backup` servisi (günlük); docs/KURULUM.md yedek bölümü
- Sonraki adımın kullanacağı: `create_backup(root, url=, store=)` → klasör; `restore_backup(klasör, url=, store=)`; compose servis adları
- Çalıştır: uv run pytest -q tests/db/test_backup.py
- Karar: D-101
- Açık/sorun: pg_restore 17 → PostgreSQL 16 bozuk (denendi: `transaction_timeout`) → imaj PGDG'den `postgresql-client-16` kurar, kod daha yeni istemciyi reddeder (`check_client`); imajdaki apt adımı burada denenemedi (deb.debian.org engelli; CI `image` işi doğrular); uzak yedek hedefi kullanıcıya sorulacak

### 01-kurulum-paketi — tamam (26ad673)
- Ne var: `Dockerfile` (hedefler `api`, `web`), `deploy/` (compose.yml, Caddyfile, .env.example, install.sh, approval-rules.example.toml), `.dockerignore`; core `approval_config.parse_rules` + CLI `approval-rules`; `api --workers`; CI `e2e` ve `image` işleri; docs/KURULUM.md
- Sonraki adımın kullanacağı: compose servisleri `db`/`api`, birimler `db`/`files` (`/data/files`), `buildowl` CLI kalıbı (`cli.py` alt komut)
- Çalıştır: ADMIN_EMAIL=<e> bash deploy/install.sh (yerel deneme: `BUILDOWL_SITE=:80`, `BUILDOWL_COOKIE_SECURE=0`)
- Karar: D-100
- Açık/sorun: sunucu sağlayıcısı, alan adı, SMTP, pilot onay limitleri kullanıcıdan bekleniyor; bu ortamda imaj derlemesi proxy CA'sı gerektirdi (yalnız yerel deneme için sarmalayıcı, depoya girmedi)

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
