# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-12/03-magaza-dagitimi (HATIRLAT: mağaza hesapları ve push sağlayıcısı kararı (Faz 12'de sorulur); gerçek kimlik sağlayıcı seçimi ve kaydı, SMTP sunucusu ve gönderen adresi — şimdilik sahte sağlayıcı/sunucu; pilot sunucu/alan adı, onay limitleri, uzak yedek hedefi; vitrin onayı D-085; Claude API anahtarı ortam değişkeni (BUILDOWL_ANTHROPIC_API_KEY/_MODEL) + api.anthropic.com ağ izni; Claude API aylık harcama sınırı (kullanıcı isteği: en son hatırlat))
**Rapor sayacı:** 2/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-13-faz-11-faz-sonu.md
**Tamamlanan fazlar:** Faz 0, Faz 1, Faz 2, Faz 3, Faz 4 (2026-12-09), Faz 5 (2026-12-11), Faz 6 (2026-12-11), Faz 7 (2026-12-11), Faz 8 (2026-12-12), Faz 9 (2026-12-12), Faz 10 (2026-12-13), Faz 11 (2026-12-13)

## Fazlar

| Faz | Ad | Adım | Durum |
| --- | --- | --- | --- |
| 0 | Temel | 6 | tamam |
| 1 | Platform | 5 | tamam |
| 2 | Contract API | 3 | tamam |
| 3 | Web temel | 11 | tamam |
| 4 | Pilot kurulum | 3 | tamam |
| 5 | Finance | 6 | tamam |
| 6 | Procurement + Supplier | 9 | tamam |
| 7 | Cost | 5 | tamam |
| 8 | Site + mobil | 5 | tamam |
| 9 | Schedule + Contract+ | 9 | tamam |
| 10 | Ops+ | 5 | tamam |
| 11 | Assistant | 8 | tamam |
| 12 | Mobil paket | 3 | aktif |

## Faz 12 — Mobil paket

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-capacitor | steps/faz-12/01-capacitor.md | tamam |
| 02-anlik-bildirim | steps/faz-12/02-anlik-bildirim.md | tamam |
| 03-magaza-dagitimi | steps/faz-12/03-magaza-dagitimi.md | bekliyor |

## Devir notları (son 3)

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

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
