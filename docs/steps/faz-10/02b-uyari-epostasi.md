# Faz 10 / 02b — Uyarı e-postası (SMTP kanalı)

**Oku:** 02a devir notu; core/notifications.py (`NotificationChannel`, `register_channel`).

**Amaç:** Bildirimler (sistem uyarısı dahil) e-postayla da gitsin.

**Yapılacaklar**
- SMTP e-posta kanalı (`register_channel`): `BUILDOWL_SMTP_*` ortam değişkenleri (parola yalnız
  deploy/.env), TLS (starttls/ssl/none); tanımsızsa kanal yok. Metin sunucu i18n'inden (kullanıcı
  dili); gönderim işlem onaylandıktan sonra, istek beklemeden; hata kaydedilir, bildirim kaybolmaz.
- Tercihler mevcut API'den (`PUT /notifications/preferences`, kanal `email`).
- Testler yerel sahte SMTP ile (ağ yok). compose ve .env.example; KURULUM.md: izleme, uyarı, SMTP.

**Bitti sayılır:** testler yeşil.

**Kapsam dışı:** web ekranları (02c), harici izleme hizmeti, SMS.
