# Faz 4 — Pilot kurulum (tamam, 2026-12-09)

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-kurulum-paketi | steps/faz-4/01-kurulum-paketi.md | tamam |
| 02-yedek-geri-yukleme | steps/faz-4/02-yedek-geri-yukleme.md | tamam |
| 03-yukseltme | steps/faz-4/03-yukseltme.md | tamam |

Devir notları: 01, 02, 03 STATUS.md'de (son 3); sonraki fazlarda buraya taşınır.

### 01-kurulum-paketi — tamam (26ad673)
- Ne var: `Dockerfile` (hedefler `api`, `web`), `deploy/` (compose.yml, Caddyfile, .env.example, install.sh, approval-rules.example.toml), `.dockerignore`; core `approval_config.parse_rules` + CLI `approval-rules`; `api --workers`; CI `e2e` ve `image` işleri; docs/KURULUM.md
- Sonraki adımın kullanacağı: compose servisleri `db`/`api`, birimler `db`/`files` (`/data/files`), `buildowl` CLI kalıbı (`cli.py` alt komut)
- Çalıştır: ADMIN_EMAIL=<e> bash deploy/install.sh (yerel deneme: `BUILDOWL_SITE=:80`, `BUILDOWL_COOKIE_SECURE=0`)
- Karar: D-100
- Açık/sorun: sunucu sağlayıcısı, alan adı, SMTP, pilot onay limitleri kullanıcıdan bekleniyor; bu ortamda imaj derlemesi proxy CA'sı gerektirdi (yalnız yerel deneme için sarmalayıcı, depoya girmedi)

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
