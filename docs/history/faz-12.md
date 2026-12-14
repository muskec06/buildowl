# Faz 12 — devir notu arşivi

### 03-magaza-dagitimi — tamam (1697124)
- Ne var: apps/mobile/scripts/native.mjs (`appVersion`, `patchAndroid`, `patchIos`, `androidReleaseArgs`, `stampVersions`), release-android.mjs (`pnpm release:android`), store/listing.json + privacy.md, test/native+store; .github/workflows/mobile-release.yml (elle); docs/MOBIL.md sürüm/imza/dağıtım/kontrol listesi; sürüm notu şablonu mobil bölümü; Faz 12 raporu
- Sonraki adımın kullanacağı: docs/MOBIL.md "Yayın kontrol listesi"; `BUILDOWL_ANDROID_*`, `BUILDOWL_MOBILE_BUILD`
- Çalıştır: cd apps/mobile && pnpm test
- Karar: D-141; değişmiş 3 karar decisions-archive'a taşındı; Faz 12 ve plan kapandı
- Açık/sorun: imzalı derleme denenmedi (SDK/macOS yok); gerçek FCM/APNs ve mağaza hesapları bekliyor

### 02-anlik-bildirim — tamam (713ac55)
- Ne var: core/push.py (`PushChannel`, `PushSender`, `FakePushSender`, `register_device`, `remove_device`, `prune`, `install`, `wait`); tablo `core_push_device` (göç 0029); `POST/DELETE /api/v1/notifications/devices` (409 `push_off`); i18n `push.*`; web app/push (`startPush`, `stopPush`, `tapPath`, `usePush`), çıkışta token silme; mobil `@capacitor/push-notifications`
- Sonraki adımın kullanacağı: `BUILDOWL_PUSH_PROVIDER`; docs/MOBIL.md "Telefon bildirimi"; gerçek gönderici `PushSender` arayüzüne
- Çalıştır: uv run pytest -q tests/db/test_push.py
- Karar: D-140
- Açık/sorun: FCM/APNs gönderici yok (hesap bekliyor); Android'de `google-services.json` olmadan push açılmamalı

### 01-capacitor — tamam (8624eda)
- Ne var: apps/mobile (Capacitor 8; scripts/config.mjs `mobileConfig`, `serverUrl`; scripts/shell.mjs `writeShell`, `offlinePage`; capacitor.config.ts); `pnpm add:android|add:ios|sync`; test/shell.test.mjs (node:test); CI `mobile` işi; docs/MOBIL.md; i18n `mobile.offline.*`
- Sonraki adımın kullanacağı: `BUILDOWL_MOBILE_SERVER_URL`; native projeler üretilir (`android/` depoda yok, eklenti eklenince `pnpm sync`); `core/notifications.py` `NotificationChannel`
- Çalıştır: cd apps/mobile && pnpm test
- Karar: D-139 (sunucu adresinden yükleme, firma başına paket)
- Açık/sorun: Gradle/APK derlemesi burada denenmedi (Android SDK indirilemedi); App Store "sarmalayıcı" riski 03'te

### 04b-faz-kapanisi — tamam (7820e8b)
- Ne var: Faz 11 raporu docs/reports/2026-12-13-faz-11-faz-sonu.md; Faz 12 adım dosyaları (docs/steps/faz-12/01-capacitor, 02-anlik-bildirim, 03-magaza-dagitimi); Faz 11 tablosu ve notları docs/history/faz-11.md'de
- Sonraki adımın kullanacağı: `apps/web` derlemesi, `main.tsx` service worker kaydı, site çevrimdışı kuyruğu (`modules/site/parts.ts`), `core/notifications.py` `NotificationChannel`
- Çalıştır: python3 scripts/progress.py
- Karar: yok; Faz 11 kapandı
- Açık/sorun: gerçek modelle ölçüm (`-m live`, `assistant-eval --provider claude`) anahtar bekliyor

## Faz 12 — Mobil paket

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-capacitor | steps/faz-12/01-capacitor.md | tamam |
| 02-anlik-bildirim | steps/faz-12/02-anlik-bildirim.md | tamam |
| 03-magaza-dagitimi | steps/faz-12/03-magaza-dagitimi.md | tamam |
