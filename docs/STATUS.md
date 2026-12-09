# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-4/03-yukseltme (kullanıcıdan bekleniyor: sunucu/alan adı, SMTP, pilot onay limitleri; vitrin onayı D-085)
**Rapor sayacı:** 2/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-09-faz-3-faz-sonu.md
**Tamamlanan fazlar:** Faz 0, Faz 1, Faz 2, Faz 3 (2026-12-09)

## Fazlar

| Faz | Ad | Adım | Durum |
| --- | --- | --- | --- |
| 0 | Temel | 6 | tamam |
| 1 | Platform | 5 | tamam |
| 2 | Contract API | 3 | tamam |
| 3 | Web temel | 11 | tamam |
| 4 | Pilot kurulum | 3 | aktif |
| 5 | Finance | 4 | bekliyor |
| 6 | Procurement + Supplier | 5 | bekliyor |
| 7 | Cost | 4 | bekliyor |
| 8 | Site + mobil | 5 | bekliyor |
| 9 | Schedule + Contract+ | 5 | bekliyor |
| 10 | Ops+ | 3 | bekliyor |
| 11 | Assistant | 4 | bekliyor |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 4 — Pilot kurulum

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-kurulum-paketi | steps/faz-4/01-kurulum-paketi.md | tamam |
| 02-yedek-geri-yukleme | steps/faz-4/02-yedek-geri-yukleme.md | tamam |
| 03-yukseltme | steps/faz-4/03-yukseltme.md | bekliyor |

## Devir notları (son 3)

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

### 07b-liste-disa-aktarma — tamam (d38f85d)
- Ne var: core `xlsx.py` (`Column`, `apply_view`, `write_table`, `select_columns`, `ExportTooLarge`), sunucu i18n modül kataloğu birleştirme (`<paket>/i18n/<dil>.json`); contract `list_export.py`, uçlar `/api/v1/contract/export/contracts.xlsx`, `/export/claims.xlsx` (süzgeçler + `columns`, `sort`, `q`, `lang`); web `DataTable.exportHref`, `app/list/exportUrl`; Faz 4 adım dosyaları, faz raporu
- Sonraki adımın kullanacağı: `buildowl api`, `migrate`, `seed`, `create-user`; `scripts/e2e.sh` (CI'ya taşınacak); `/api/v1/health`
- Çalıştır: bash scripts/e2e.sh (31 kontrol)
- Karar: D-099
- Açık/sorun: vitrin onayı; firma (taraf) yönetim ekranı yok; e2e CI'da değil

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
