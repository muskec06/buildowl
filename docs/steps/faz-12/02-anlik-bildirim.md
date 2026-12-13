# Faz 12 / 02 — Anlık bildirim

**Oku:** 01 devir notu; D-073, D-074, D-130; `buildowl/core/notifications.py`
(`NotificationChannel`, `register_channel`), `buildowl/core/mail.py` (kanal örneği).

**Amaç:** Onay bekleyen belge, gecikme uyarısı gibi bildirimler telefona anlık gelsin;
kullanıcı tercihlerinden kanal olarak açılıp kapansın.

**Yapılacaklar**
- Çekirdek: cihaz kaydı tablosu (org, kullanıcı, platform, belirteç, son görülme; çıkışta ve
  geçersiz belirteçte silinir), `POST/DELETE /api/v1/notifications/devices`.
- `PushChannel` (`NotificationChannel`): commit sonrası gönderim (e-posta kanalıyla aynı
  desen); sağlayıcı arayüzü arkasında FCM (Android) / APNs (iOS); içerikte tutar yok, yalnız
  başlık + bağlantı (gizlilik).
- Tercih ekranına "Anlık bildirim" kanalı (i18n); uygulamada izin isteme ve bildirime
  dokununca ilgili ekrana gitme.
- Testler: sahte push sağlayıcısı (yerel, ağ yok); geçersiz belirteç temizliği.

**Bitti sayılır:** testler ve e2e sahte sağlayıcıyla yeşil; KURULUM'da push ayarları.

**Kapsam dışı:** web push (tarayıcı). Firebase projesi ve Apple anahtarı kullanıcıya sorulur
(dış hizmet kararı); adım onları beklemeden sahte sağlayıcıyla biter.
