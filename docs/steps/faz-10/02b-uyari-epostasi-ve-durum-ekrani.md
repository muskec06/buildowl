# Faz 10 / 02b — Uyarı e-postası ve "Sistem durumu" ekranı

**Oku:** 02a devir notu; core/notifications.py (`NotificationChannel`); `@/design`.

**Amaç:** Uyarılar yöneticiye e-postayla da gitsin; yönetici durumu ekranda görsün.

**Yapılacaklar**
- SMTP e-posta kanalı (`register_channel`): `BUILDOWL_SMTP_*` ortam değişkenleri (parola yalnız
  deploy/.env), TLS; tanımsızsa kanal yok. Bildirim türleri e-posta metni i18n'den; tercihler
  mevcut tercih ekranından. Testler yerel sahte SMTP ile (ağ yok).
- Web: yönetici "Sistem durumu" sayfası (bulgular, son yedek, disk, hata sayısı, sürüm);
  menü yalnız `core.system.read`; i18n; vitest + e2e.
- KURULUM.md: izleme, uyarı ve SMTP ayarı.

**Bitti sayılır:** testler ve e2e yeşil.

**Kapsam dışı:** harici izleme hizmeti (ücretli/dış hizmet — kullanıcıya sorulur), SMS.
