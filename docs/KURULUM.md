# Kurulum (tek sunucu, Docker Compose)

Gereken: Docker Engine + Compose eklentisi, alan adı (HTTPS için 80/443 açık). Ayrıntılı kararlar:
PROJECT.md bölüm 7 "İşletim", DECISIONS D-100.

1. Depoyu sunucuya alın; `cp deploy/.env.example deploy/.env` ve doldurun:
   `BUILDOWL_SITE` (alan adı; yerel denemede `:80`), `BUILDOWL_SECRET_KEY` ve
   `BUILDOWL_DB_PASSWORD` (rastgele, uzun). `deploy/.env` git'e girmez.
2. `ADMIN_EMAIL=<e-posta> bash deploy/install.sh` — imajları derler, göçleri ve tohum veriyi
   uygular, ilk yöneticiyi oluşturur (parola sorulur), servisleri başlatır. Tekrar çalıştırılabilir.
3. Onay kuralları: `deploy/approval-rules.example.toml`'u kopyalayıp düzenleyin, sonra
   `docker compose -f deploy/compose.yml run --rm -v "$PWD/deploy:/cfg:ro" api buildowl approval-rules /cfg/<dosya>.toml --dry-run`
   (çıktı doğruysa `--dry-run` olmadan).
4. Mevcut Excel listesi: `docker compose -f deploy/compose.yml run --rm -v "<klasör>:/in:ro" api buildowl import-xlsx /in/<dosya>.xlsx --dry-run`
   (doğrulama OK ise `--approve` ile kalıcı).
5. Kullanıcı: `docker compose -f deploy/compose.yml run --rm api buildowl create-user --email <e> --name <ad> --role <rol>`
   (rol: viewer, editor, approver, finance, admin; `--project <kod>` yalnız o proje).

Durum: `docker compose -f deploy/compose.yml ps`; sağlık: `https://<alan>/api/v1/health`.
Yedek ve sürüm yükseltme: Faz 4 / 02–03.
