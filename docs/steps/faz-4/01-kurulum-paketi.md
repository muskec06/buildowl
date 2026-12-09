# Faz 4 / 01 — Kurulum paketi

**Oku:** PROJECT.md bölüm 7 "İşletim: yedek, yükseltme, geri dönüş" (grep); CLAUDE.md Araçlar;
faz-3/07b devir notu; D-001.

**Amaç:** Tek sanal sunucuya Docker Compose ile kurulabilen, sürüm etiketli paket.

**Yapılacaklar**
- `Dockerfile` (çok aşamalı: web derlemesi → statik dosyalar; Python 3.12 + uv ile API) ve
  `deploy/compose.yml`: postgres 16, api, caddy (otomatik TLS, `/api` → api, geri kalan → statik).
- `deploy/.env.example` (gizli değer yok); ayarlar yalnız ortam değişkeninden (`config.py`).
- İlk kurulum: `deploy/install.sh` = göç + tohum + ilk yönetici (`create-user --role admin`),
  tekrar çalıştırılabilir; sağlık ucu `/api/v1/health` compose healthcheck'e bağlı.
- Onay kuralları ve rolleri CLI'dan yüklenebilir (`buildowl approval-rules <yaml>`), pilot örneği
  kurgusal değerlerle.
- e2e betiği CI'da (GitHub Actions + PostgreSQL servisi; faturalandırma açıksa yalnız yerel).

**Dur ve sor:** sunucu sağlayıcısı, alan adı, SMTP hizmeti, pilot onay limitleri ve rolleri
(maliyet / dış hizmet / ürün kararları).

**Bitti sayılır:** temiz bir makinede `docker compose up` sonrası giriş, sözleşme listesi ve Excel
dışa aktarma çalışır (yerel duman testi); pytest + ruff + web testleri temiz; push.

**Kapsam dışı:** yedek (02), yükseltme/geri dönüş (03), SSO (Faz 10), izleme (Faz 10).
