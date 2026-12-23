# Kurulum (tek sunucu, Docker Compose)

Gereken: Docker Engine + Compose eklentisi, alan adı (HTTPS için 80/443 açık). Ayrıntılı kararlar:
PROJECT.md bölüm 7 "İşletim", DECISIONS D-100.

`docker compose` komutları `deploy/` klasöründe çalıştırılır (`cd deploy`).

1. Depoyu sunucuya alın; `cp deploy/.env.example deploy/.env` ve doldurun:
   `BUILDOWL_SITE` (alan adı; yerel denemede `:80`), `BUILDOWL_SECRET_KEY` ve
   `BUILDOWL_DB_PASSWORD` (rastgele, uzun). `deploy/.env` git'e girmez.
2. `ADMIN_EMAIL=<e-posta> bash deploy/install.sh` — imajları derler, göçleri ve tohum veriyi
   uygular, ilk yöneticiyi oluşturur (parola sorulur), servisleri başlatır. Tekrar çalıştırılabilir.
3. Onay kuralları: Yönetim → Onay kuralları ekranından ya da dosyadan: `deploy/approval-rules.example.toml`'u kopyalayıp düzenleyin, sonra
   `docker compose run --rm -v "$PWD:/cfg:ro" api buildowl approval-rules /cfg/<dosya>.toml --dry-run`
   (çıktı doğruysa `--dry-run` olmadan).
4. Mevcut Excel listesi: `docker compose run --rm -v "<klasör>:/in:ro" api buildowl import-xlsx /in/<dosya>.xlsx --dry-run`
   (doğrulama OK ise `--approve` ile kalıcı). "ÖDEME GİRİŞİ" sayfası da aktarılır; ödenen avans ve hakediş ödemeleri
   Excel toplamıyla karşılaştırılır. Tarihsiz ödeme satırı reddedilir: tarihi Excel'e yazın ya da
   `--undated-payments YYYY-AA-GG` verin.
5. Kullanıcı ve projeler: uygulamada Yönetim → Kullanıcılar / Projeler. Komut satırından (ör. yönetici girişi
   kaybolduysa): `docker compose run --rm api buildowl create-user --email <e> --name <ad> --role <rol>`
   (rol: viewer, editor, approver, finance, admin; `--project <kod>` yalnız o proje).
6. Tanıtım verisi (isteğe bağlı): `docker compose run --rm api buildowl demo` kayıt içermeyen kuruluşa kurgusal bir
   proje yükler; kayıt varsa çalışmaz. Geri alma komutu yoktur: gerçek verinin gireceği kuruluşa yüklemeyin,
   ayrı bir kurulumda deneyin. Kullanım kılavuzu: docs/KILAVUZ.md.

Durum: `docker compose ps`; sağlık: `https://<alan>/api/v1/health`.

Parola: yöneticinin verdiği parolayı kullanıcı ilk girişte değiştirir. "Parolamı unuttum" yalnız e-posta (SMTP)
ayarlıysa ve `BUILDOWL_PUBLIC_URL` doluysa giriş ekranında görünür.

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
4. `docker compose up -d`; giriş ekranında
   "<ad> ile giriş yap" düğmesi çıkar. Her giriş ve ret denetim kaydına `method: oidc` ile yazılır.

## Dosya deposu (S3)
Varsayılan depo sunucudaki `files` birimidir. S3 uyumlu depo için `deploy/.env`:
`BUILDOWL_STORAGE=s3`, `BUILDOWL_S3_BUCKET` (önceden açılmış kova), `BUILDOWL_S3_ENDPOINT` (AWS
dışındaki sağlayıcıda), `BUILDOWL_S3_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`.
Anahtarın kovada okuma, yazma, silme ve listeleme (`s3:ListBucket`) yetkisi olmalı.
Dosyalar tarayıcıya kısa süreli bağlantıyla doğrudan depodan gelir: adres kullanıcıların ağından
da https ile açılabilmelidir.

## Virüs taraması (isteğe bağlı)
Varsayılan kapalıdır. Açmak için `deploy/.env` içine `COMPOSE_PROFILES=clamav` ve
`BUILDOWL_CLAMAV=clamav:3310` yazıp `docker compose up -d` çalıştırın (yaklaşık 1,5 GB ek bellek;
imzalar ilk açılışta iner, birkaç dakika sürer). Açıkken zararlı dosya reddedilir; tarayıcı yanıt
vermezse hiçbir dosya kabul edilmez ve "Sistem durumu" ekranı uyarır. Daha önce yüklenmiş dosyalar
taranmaz. Başka sunucudaki bir clamd de kullanılabilir (`host:port`).

## Firma içi sertifika
Kimlik sağlayıcı, posta sunucusu veya depo firmanın kendi sertifika otoritesini kullanıyorsa:
`cat /etc/ssl/certs/ca-certificates.crt firma-ca.pem > deploy/ca.pem`, sonra
`deploy/compose.override.yml` (git'e girmez; `install.sh` ve `upgrade.sh` de okur):
```yaml
x-ca: &ca
  environment: { SSL_CERT_FILE: /etc/buildowl/ca.pem, AWS_CA_BUNDLE: /etc/buildowl/ca.pem }
  volumes: ["./ca.pem:/etc/buildowl/ca.pem:ro"]
services: { api: *ca, backup: *ca, ops: *ca }
```

## Prova
`rehearsal` iş akışı (GitHub Actions; `scripts/rehearsal/run.sh local|s3`) bu belgeyi ve
TASIMA.md'yi gerçek bileşenlerle baştan sona dener: https kurulum, tek oturum açma, e-posta,
dosya deposu, uçtan uca testler, yükseltme, bozuk sürümden geri dönüş, taşıma.

## Eşzamanlı kullanıcı
API süreç sayısı `deploy/.env` içinde `BUILDOWL_API_WORKERS` (varsayılan 2). Her süreç bir işlemci
çekirdeği ve en çok 15 veritabanı bağlantısı kullanır; çekirdek sayısını ve 4'ü geçmeyin.
Ölçüm: `scripts/load.py` 4 çekirdekli deneme makinesinde, 13 bin hakediş ve 200 bin fotoğraf
kaydıyla ekran süresinin ortancası: 50 kişi 2 süreçle 0,1 sn; 100 kişi 2 süreçle 0,7 sn, 4 süreçle 0,1 sn.

## İzleme ve uyarılar
- `ops` servisi saatte bir `buildowl ops-check --alert` çalıştırır: veritabanı, dosya deposu,
  bekleyen göç, son yedeğin yaşı, disk boşluğu ve son 24 saatin sunucu hataları (5xx) (D-129).
  Bulgu varsa "Sistem uyarısı" bildirimi `core.system.read` izinli kullanıcılara (yönetici) gider;
  aynı bulgular 24 saat içinde tekrar gönderilmez. Elle:
  `docker compose exec api buildowl ops-check` (çıkış 0 sorun yok,
  1 uyarı, 2 kritik). Yöneticiler durumu `GET /api/v1/admin/status` ile de görür.
- Aynı servis `buildowl remind` çalıştırır: çek vadesi, sözleşme bitişi, firma belgesi ve sipariş
  teslimi için sabah 08.00'den sonra bildirim gönderir, aynı kayıt için tekrar etmez (D-170).
  Kaç gün önce haber verileceği **Ayarlar** ekranındadır.
- Eşikler kurum parametresidir: `ops.backup_max_age_hours` (26), `ops.disk_min_free_percent`
  (10), `ops.errors_max_24h` (20).
- Sağlık ucu `/api/v1/health` veritabanına ulaşamazsa 503 döner; her yanıtta `X-Request-ID`
  vardır ve API logu satır başına bir JSON kaydıdır (`docker compose logs api`; loglar
  servis başına 5×10 MB ile döner). Hata bildiriminde istek kimliğini isteyin.
- E-posta (D-130): `deploy/.env` içine `BUILDOWL_SMTP_HOST`, `BUILDOWL_SMTP_FROM` (gönderen),
  gerekirse `BUILDOWL_SMTP_USER` / `BUILDOWL_SMTP_PASSWORD` (yalnız bu dosyada),
  `BUILDOWL_SMTP_TLS` (`starttls` varsayılan, port 587; `ssl` 465; `none` 25) ve
  `BUILDOWL_SMTP_PORT`. Postadaki bağlantı için `BUILDOWL_PUBLIC_URL` de girilmelidir. Tanımlıysa
  tüm bildirimler (onay bekleyen, onaylanan, geri gönderilen, sistem uyarısı) e-postayla da
  gider; kullanıcı tür başına e-postayı kapatabilir. Gönderilemeyen posta loglanır, uygulama
  içi bildirim yine durur.
- Telefon bildirimi (D-140): mobil uygulama içindir (docs/MOBIL.md). `BUILDOWL_PUSH_PROVIDER`
  boşsa kapalıdır; gerçek sağlayıcı (Firebase/APNs) hesaplar açılınca eklenecek, şimdilik
  yalnız `fake` (test). Açıkken tercihler ekranında "Telefon bildirimi" sütunu çıkar; metin kısa
  olur, tutar ve geri gönderme notu içermez.

## Yapay zekâ asistanı
- Asistan isteğe bağlıdır; kapalıyken uygulama eksiksiz çalışır (D-132, D-134). Sorular ve
  araç çıktıları (ekrandaki rakamlar) model sağlayıcısına (Claude API) gider; kullanım bazlı
  ücretlidir. Anthropic hesabında aylık harcama sınırı tanımlayın.
- `deploy/.env` içine `BUILDOWL_ANTHROPIC_API_KEY` (yalnız bu dosyada; depoya girmez) ve
  `BUILDOWL_ANTHROPIC_MODEL` (Anthropic belgelerindeki güncel Haiku sınıfı model kimliği)
  yazın; ikisi de dolu değilse asistan "yapılandırılmamış" görünür. Sunucu `api.anthropic.com`
  adresine HTTPS ile çıkabilmelidir.
- Kurum parametreleri (Yönetim → Ayarlar ekranından değiştirilir):
  `assistant.enabled` (`1` açık; varsayılan kapalı), `assistant.mask_parties` (`1` varsayılan:
  firma adları sağlayıcıya "Firma-N" olarak gider, yanıtta geri konur),
  `assistant.daily_limit_user` (30 soru/gün), `assistant.daily_limit_org` (300),
  `assistant.max_rows` (araç başına en çok 50 satır). Açmak için: Yönetim → Ayarlar → Asistan.
- Panel yalnız `assistant.use` izni olanlara (tüm temel roller) ve asistan açık ve
  yapılandırılmışken görünür; yanıttaki rakam ekran verisinde bulunamazsa uyarı çıkar. Her soru
  ve kullanılan araçlar denetim kaydına yazılır; günlük kullanım `GET /api/v1/assistant/usage`.
- Model değiştirmeden önce değerlendirme seti (`evals/assistant/cases.toml`, örnek veriyle;
  veri tek işlemde kurulup geri alınır, veritabanında iz kalmaz):
  `docker compose exec api buildowl assistant-eval --provider claude --cases /yol/cases.toml --limit 5`
  (ücretli; her soru bir sohbet sorusu kadar). Çıktı: soru başına araç isabeti, rakam isabeti,
  doğrulanamayan rakam; sonda toplam başarı oranı (`--fail-under 0.8` gibi eşik verilebilir).

## Mobil uygulama
- Telefon uygulaması (Android/iOS) firma sunucusunu açar; paket üretimi ve ayarlar
  docs/MOBIL.md'de. Sunucunun https ile erişilebilir olması yeterlidir; sunucuda ek ayar yok.

## Yedek ve geri yükleme
- `backup` servisi her gün `BUILDOWL_BACKUP_DIR` altına doğrulanmış yedek alır
  (`buildowl-<UTC zaman>/`: `db.dump`, `files/`, `manifest.json`), en yeni `BUILDOWL_BACKUP_KEEP` tanesi kalır.
  Elle: `docker compose run --rm backup "buildowl backup --dir /backups"`.
- Her yedek geçici veritabanına açılıp tablo parmak izleri (satır sayısı + özet) karşılaştırılır;
  `manifest.json` yoksa yedek geçersizdir. Yedek klasörünü sunucu dışına da kopyalayın.
- Geri yükleme yalnız boş veritabanına: servisleri durdurun, `db` birimini yeniden oluşturun, göç
  uygulamadan `docker compose run --rm --no-deps api buildowl restore /backups/<yedek>`.
  Parmak izleri ve dosya özetleri tutmazsa işlem hata verir.

## Başka sunucuya taşıma
Adımlar ve doğrulama (`buildowl verify-restore`): docs/TASIMA.md.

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
