# Faz 1 / 05 — Bildirim

**Oku:** PROJECT.md bölüm 4 (olaylar), bölüm 9 (mobil; anlık bildirim Faz 12).

**Amaç:** Olaylardan kullanıcıya uygulama içi bildirim; kanal eklemeye açık yapı.

**Yapılacaklar**
- `core/notifications`: bildirim kaydı (alıcı, tür, belge bağlantısı, okundu), olay dinleyicisi
  (ör. onay bekleyen belge → onaylayıcıya bildirim). Metinler i18n anahtarı ile (TR + EN).
- `NotificationChannel` arayüzü: uygulama içi (şimdi); e-posta ve anlık bildirim sonra eklenir.
- Kullanıcı tercihleri (tür bazında aç/kapa), okunmamış sayısı, toplu okundu.
- API: liste (imleçli, `updated_after`), okundu işaretle.
- Faz 1 sonu: STATUS'ta Faz 1 tamam; Faz 2 adım dosyaları PROJECT.md bölüm 12'den yazılır; faz raporu.

**Bitti sayılır:** onaya gönderilen belge onaylayıcıda bildirim üretir (test); faz raporu; push.

**Kapsam dışı:** E-posta sunucusu/SMTP hesabı (dış hizmet kararı), anlık bildirim (Faz 12), ekranlar.
