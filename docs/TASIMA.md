# Firma sunucusuna taşıma

Pilot (veya herhangi bir) BuildOwl sunucusundan yenisine kayıpsız geçiş. Tek sunuculu Docker
Compose kurulumu içindir (çok sunuculu kurulum kapsam dışı). Kurulum ayrıntıları: KURULUM.md.
`dc` kısaltması: `deploy/` klasöründe `docker compose`.

## Ön koşullar
- Yeni sunucu: Docker Engine + Compose, 80/443 açık, eski sunucudan dosya kopyalanabilir (ssh/rsync).
- İki sunucuda **aynı sürüm**: yeni sunucuda `git checkout v<sürüm>` (eskideki sürüm; `GET /api/v1/health`
  `version` alanı). Sürüm yükseltmesi taşımadan önce veya sonra, ayrı yapılır.
- `deploy/.env` eski sunucudan kopyalanır. `BUILDOWL_SECRET_KEY` aynı kalmalıdır (oturumlar
  onunla imzalı, iki adımlı doğrulama sırları onunla şifreli; değişirse bu kullanıcılar doğrulamayı
  yeniden kurar); `BUILDOWL_DB_PASSWORD` yeni sunucuda değiştirilebilir. Alan adı
  değişiyorsa `BUILDOWL_SITE`, `BUILDOWL_PUBLIC_URL` ve kimlik sağlayıcıdaki yönlendirme adresi
  güncellenir.
- Bir gün önce alan adının DNS TTL değerini 300 saniyeye indirin. Kullanıcılara bakım saatini duyurun.
- Dosya deposu S3 ise iki sunucu aynı kovayı kullanabilir; dosyalar kopyalanmaz, yalnız denetlenir.

## 1. Eski sunucu: dondur, raporla, yedekle
```
dc stop web api ops                      # bakım: kimse yazamaz (veritabanı açık kalır)
dc run --rm --no-deps api buildowl verify-restore --json /backups/eski-rapor.json
dc run --rm --no-deps backup "buildowl backup --dir /backups"   # --no-deps: api kapalı kalsın
```
`verify-restore` "ok" demeli (göç güncel, eksik dosya yok). Rapor; tablo satır sayıları ve
parmak izleri ile her tutar sütununun toplamını (ör. `contract_claim.gross`) içerir.

## 2. Yedeği taşı
```
rsync -a deploy/backups/buildowl-<zaman> deploy/backups/eski-rapor.json yeni:<depo>/deploy/backups/
scp deploy/.env yeni:<depo>/deploy/.env
```

## 3. Yeni sunucu: kur, geri yükle, doğrula
```
dc build
dc up -d --wait db
dc run --rm --no-deps api buildowl restore /backups/buildowl-<zaman>
dc run --rm --no-deps api buildowl verify-restore \
  --against /backups/buildowl-<zaman> --compare /backups/eski-rapor.json
```
- `install.sh` çalıştırılmaz (göç ve tohum boş veritabanını doldurur; geri yükleme boş ister).
- `restore` tablo parmak izlerini ve dosya özetlerini yedekle karşılaştırır; tutmazsa durur.
- `verify-restore` "ok" ve çıkış kodu 0 olmalı. Fark varsa `differs …` satırları neyin
  tutmadığını gösterir; taşımaya devam etmeyin, eski sunucuyu açıp nedenini bulun.
- Elle kontrol: yönetici olarak girip bir projenin özet panosundaki toplamları ve bir sözleşmenin
  hakediş listesini eski sunucunun Excel dışa aktarımıyla karşılaştırın; birkaç eki açın.

## 4. Aç ve DNS'i çevir
```
dc up -d
```
DNS kaydını yeni sunucunun adresine çevirin. Caddy sertifikayı DNS yeni adresi gösterince alır.
`https://<alan>/api/v1/health` "ok" ve doğru sürüm; yönetici "Sistem durumu" sayfasında bulgu yok
(ilk günlük yedek alınana kadar "Yedek bulunamadı" uyarısı beklenir).

## 5. Eski sunucuyu salt-okunur yap
```
dc exec db psql -U buildowl -c "ALTER DATABASE buildowl SET default_transaction_read_only = on"
dc stop backup
```
Eski sunucu en az 30 gün bu hâlde ve kapalı uygulamayla saklanır; sonra yedeği arşivlenip silinir.

## Geri dönüş
Yeni sunucuda sorun çıkarsa (ilk gün): DNS'i eski adrese çevirin,
`ALTER DATABASE buildowl SET default_transaction_read_only = off` ve `dc up -d`. Yeni sunucuda bu
arada girilen kayıtlar elle aktarılır; bu yüzden geri dönüş kararı ilk saatlerde verilmelidir.

## Tatbikat
Aynı akış iki geçici veritabanı arasında otomatik denenir:
`uv run pytest -q -m slow tests/db/test_backup.py` (`test_move_drill_between_two_databases`:
rapor → yedek → geri yükleme → `verify-restore` karşılaştırması; kayıp dosya ve değişen tutar yakalanır).
