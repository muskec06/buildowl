# Faz 13 / 02 — Kalan yarış durumları ve web güvenlik başlığı

**Oku:** 01 devir notu; D-142; `contract/closeout.py`, `contract/service.py`,
`procurement/service.py`, `finance/service.py` (iptal vetoları).

**Amaç:** Bir belgeye bağlı kayıt açılırken üst belge aynı anda değişirse kural delinmesin.

**Yapılacaklar**
- Üst belgeyi kilitle, sonra denetle: teminat iadesi toplamı (`ReleaseExceeds`), hakediş/ek iş ↔
  sözleşme iptali ve kesin hesap, teslimat ↔ sipariş iptali, ödeme dağıtımı ↔ hedef iptali,
  tekliften sipariş (çift sipariş). Her biri önce başarısız testle gösterilir.
- `Caddyfile`: Content-Security-Policy; S3 görselleri ve Capacitor kabuğu bozulmadan.
- Cihaz belirteci URL yolunda (istek günlüğüne düşer): gövdeye taşı.

**Bitti sayılır:** testler ve e2e temiz; CSP Caddy ile tarayıcıda denenmiş.

**Kapsam dışı:** gerçek FCM/APNs, SMTP, SSO.
