# Faz 14 / 01 — Sunucusuz tam kurulum provası

**Oku:** docs/KURULUM.md, docs/TASIMA.md, `deploy/`, `.github/workflows/ci.yml`.

**Amaç:** Pilot sunucuda yapılacak her şey, sunucu istemeden GitHub Actions'ta gerçek
bileşenlerle denenmiş olsun.

**Yapılacaklar**
- `scripts/rehearsal/run.sh <local|s3>`: `install.sh` ile gerçek Compose kurulumu; HTTPS (Caddy
  iç sertifikası), S3 uyumlu depo, SMTP (STARTTLS + parola), gerçek kimlik sağlayıcı (Keycloak).
- Uçtan uca testler bu kurulumda; e-posta gelen kutusunda; dosyalar depoda ve tarayıcıda.
- Yükseltme; göçü veriyi bozup düşen sürümde otomatik geri dönüş; başka sunucuya taşıma.
- `rehearsal` iş akışı (local ve s3). Çıkan hatalar düzeltilir.

**Bitti sayılır:** iki kip de GitHub Actions'ta yeşil; CI yeşil.

**Kapsam dışı:** Let's Encrypt (alan adı ister), Android (02), gerçek model.
