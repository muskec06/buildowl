# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-10/03-firma-sunucusuna-tasima-kilavuzu (HATIRLAT: gerçek kimlik sağlayıcı seçimi ve kaydı kullanıcıda — şimdilik sahte sağlayıcı; pilot sunucu/alan adı, SMTP, onay limitleri, uzak yedek; vitrin onayı D-085) (pilot kurulum için kullanıcıdan bekleniyor: sunucu/alan adı, SMTP, pilot onay limitleri, uzak yedek hedefi; vitrin onayı D-085)
**Rapor sayacı:** 0/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-13-faz-10-ara.md
**Tamamlanan fazlar:** Faz 0, Faz 1, Faz 2, Faz 3, Faz 4 (2026-12-09), Faz 5 (2026-12-11), Faz 6 (2026-12-11), Faz 7 (2026-12-11), Faz 8 (2026-12-12), Faz 9 (2026-12-12)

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
| 10 | Ops+ | 5 | aktif |
| 11 | Assistant | 4 | bekliyor |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 10 — Ops+

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-sso-oidc | steps/faz-10/01-sso-oidc.md | tamam |
| 02a-izleme-api | steps/faz-10/02a-izleme-api.md | tamam |
| 02b-uyari-epostasi | steps/faz-10/02b-uyari-epostasi.md | tamam |
| 02c-durum-ve-tercih-ekranlari | steps/faz-10/02c-durum-ve-tercih-ekranlari.md | tamam |
| 03-firma-sunucusuna-tasima-kilavuzu | steps/faz-10/03-firma-sunucusuna-tasima-kilavuzu.md | bekliyor |

## Devir notları (son 3)

### 02c-durum-ve-tercih-ekranlari — tamam (0ea4831)
- Ne var: web `app/system/SystemStatus.tsx` (`/system`, menü yalnız `core.system.read`), `app/NotificationPreferences.tsx` (`/settings/notifications`, bildirim panelinden bağlantı); hooks `useSystemStatus`, `useNotificationPreferences`, `useSetNotificationPreference`; `Checkbox hideLabel`; e2e `system.e2e.mjs`; ara rapor
- Sonraki adımın kullanacağı: KURULUM.md "İzleme ve uyarılar"; `buildowl ops-check`
- Çalıştır: bash scripts/e2e.sh
- Karar: yok (D-129/D-130 uygulandı); tercih anahtarı sunucu yanıtına kadar yerel durumda tutulur
- Açık/sorun: gerçek SMTP ve kimlik sağlayıcı denemesi kullanıcı bilgisi bekliyor

### 02b-uyari-epostasi — tamam (1ee94ba)
- Ne var: core/mail.py (`SmtpSettings.from_env`, `compose`, `send`, `EmailChannel`, `install`, `wait`; posta commit sonrası iş parçacığında), config `smtp_settings`, `notifications.channel`; tests/fake_smtp.py (`FakeSmtp`); compose/.env.example SMTP; KURULUM "İzleme ve uyarılar"
- Sonraki adımın kullanacağı: tercih kanalları `in_app`, `email` (`GET/PUT /notifications/preferences`); `GET /admin/status`
- Çalıştır: uv run pytest -q tests/db/test_mail.py
- Karar: D-130; adım bölündü — web ekranları 02c'de
- Açık/sorun: gerçek SMTP bilgisi kullanıcıda (sunucu, gönderen adresi)

### 02a-izleme-api — tamam (bc35b94)
- Ne var: core/ops.py (collect, evaluate, check, alert, record_error, prune_errors, latest_backup), core/api/observe.py (X-Request-ID, JSON log), core/api/admin.py (GET /admin/status), core_request_error (0027), /health DB'ye bakar (503)
- Sonraki adımın kullanacağı: GET /api/v1/admin/status → SystemStatusOut; ops.alert bildirimi (24 saatte bir); izin core.system.read (admin)
- Çalıştır: uv run buildowl ops-check [--alert] (çıkış 0/1/2)
- Karar: D-129 (eşikler ops.* parametresi; compose'da saatlik ops servisi + log döndürme)
- Açık/sorun: e-posta kanalı 02b'de, ekranlar 02c'de

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
