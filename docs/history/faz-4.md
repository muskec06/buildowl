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
