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

## Tek oturum açma (OpenID Connect)

Firma hesabıyla giriş (Microsoft Entra, Google Workspace, Keycloak vb.; D-128). Yerel parola
girişi her durumda açık kalır (ilk yönetici ve acil durum için).

1. Kimlik sağlayıcıda bir "web uygulaması" kaydı açın. Yönlendirme (redirect) adresi:
   `https://<alan>/api/v1/auth/oidc/callback`; kapsamlar `openid email profile`.
2. `deploy/.env`: `BUILDOWL_PUBLIC_URL=https://<alan>`, `BUILDOWL_OIDC_ISSUER` (sağlayıcının
   issuer adresi; örn. Entra `https://login.microsoftonline.com/<tenant>/v2.0`),
   `BUILDOWL_OIDC_CLIENT_ID`, `BUILDOWL_OIDC_CLIENT_SECRET` (yalnız bu dosyada), düğme adı
   `BUILDOWL_OIDC_LABEL` (örn. `Microsoft`).
3. Kullanıcılar e-postayla eşleşir: önce `create-user` ile açın, rollerini verin. İsterseniz
   `BUILDOWL_OIDC_ALLOWED_DOMAINS=firma.com.tr` ile alan adını sınırlayın; ayrıca
   `BUILDOWL_OIDC_AUTO_CREATE=1` ilk girişte rolsüz kullanıcı açar (yönetici rol verir).
   Birden çok firma (org) varsa `BUILDOWL_OIDC_ORG_ID` zorunludur.
4. `bash deploy/upgrade.sh` (veya `docker compose -f deploy/compose.yml up -d`); giriş ekranında
   "<ad> ile giriş yap" düğmesi çıkar. Her giriş ve ret denetim kaydına `method: oidc` ile yazılır.

## Yedek ve geri yükleme
- `backup` servisi her gün `BUILDOWL_BACKUP_DIR` altına doğrulanmış yedek alır
  (`buildowl-<UTC zaman>/`: `db.dump`, `files/`, `manifest.json`), en yeni `BUILDOWL_BACKUP_KEEP` tanesi kalır.
  Elle: `docker compose -f deploy/compose.yml run --rm backup "buildowl backup --dir /backups"`.
- Her yedek geçici veritabanına açılıp tablo parmak izleri (satır sayısı + özet) karşılaştırılır;
  `manifest.json` yoksa yedek geçersizdir. Yedek klasörünü sunucu dışına da kopyalayın.
- Geri yükleme yalnız boş veritabanına: servisleri durdurun, `db` birimini yeniden oluşturun, göç
  uygulamadan `docker compose -f deploy/compose.yml run --rm --no-deps api buildowl restore /backups/<yedek>`.
  Parmak izleri ve dosya özetleri tutmazsa işlem hata verir.

## Sürüm yükseltme
1. Yeni sürümün kaynağını alın: `git fetch --tags && git checkout v<sürüm>`; sürüm notunu okuyun
   (`docs/releases/`).
2. `bash deploy/upgrade.sh <sürüm>`: uygulama durur → eski imajla doğrulanmış yedek →
   `buildowl-api:<sürüm>`, `buildowl-web:<sürüm>` derlenir → `migrate` → `seed` (yeni izinler) → başlatma → sağlık ucu
   (`/api/v1/health`) yeni sürümü bildirmeli.
3. Göç, tohum, başlatma veya sağlık denetimi başarısızsa betik kendisi geri döner: `deploy/.env` eski
   sürüme, veritabanı silinip yedekten geri yüklenir, eski imajlar başlar; çıkış kodu 1.
   Geri göç yazılmaz (D-102). Yedek alınamazsa hiçbir şey değişmez.
- Kesinti süresi: yedek + göç + başlatma (pilot ölçeğinde birkaç dakika); duyuruyu önceden yapın.
- Hazır imajla: `SKIP_BUILD=1 bash deploy/upgrade.sh <sürüm>`; bekleme süresi `UPGRADE_WAIT` (sn).
