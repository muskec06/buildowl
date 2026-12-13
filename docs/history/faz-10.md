# Faz 10 — devir notu arşivi

### 03-firma-sunucusuna-tasima-kilavuzu — tamam (a7302ec)
- Ne var: docs/TASIMA.md (dondur → rapor + yedek → restore → doğrula → DNS → salt-okunur, geri dönüş); core/verify.py (`report`, `compare`, `Report`; tutar sütunu toplamları), `buildowl verify-restore [--against <yedek>] [--compare <rapor>] [--json]`; backup `referenced_files`; tatbikat `test_move_drill_between_two_databases` (slow); Faz 10 raporu; Faz 11 adım dosyaları
- Sonraki adımın kullanacağı: `core/tools.py` (`describe_tools`, `call_tool`), registry `AssistantTool`; `uv run buildowl new-module assistant`
- Çalıştır: uv run pytest -q -m slow tests/db/test_backup.py
- Karar: D-131; Faz 10 kapandı
- Açık/sorun: tatbikat gerçek sunucuda yapılmadı; gerçek IdP/SMTP denemesi kullanıcı bilgisi bekliyor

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

### 01-sso-oidc — tamam (8e7ad3c)
- Ne var: core/auth/oidc.py (`Settings.from_env`, `discover`, `authorization_url`, `flow_cookie`/`read_flow`, `exchange`, `verify_id_token`, `sign_in`); uçlar `GET /auth/oidc/config|start|callback`; config `public_url`, `oidc_settings`; giriş ekranında sağlayıcı düğmesi + `?sso_error`; tests/fake_oidc.py (pytest MockTransport + e2e sunucusu :8099); e2e `sso.e2e.mjs`; KURULUM.md "Tek oturum açma"
- Sonraki adımın kullanacağı: denetim kaydı `login`/`login_failed` (`changes.method`), `config.public_url()`; e2e.sh yan süreç deseni (fake_oidc)
- Çalıştır: uv run pytest -q tests/db/test_oidc.py
- Karar: D-128
- Açık/sorun: gerçek sağlayıcı (Entra/Google/Keycloak) seçimi ve kaydı kullanıcıda — hatırlatılacak; e2e'de "Giriş yap" seçicileri `exact` oldu

## Faz 10 — Ops+

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-sso-oidc | steps/faz-10/01-sso-oidc.md | tamam |
| 02a-izleme-api | steps/faz-10/02a-izleme-api.md | tamam |
| 02b-uyari-epostasi | steps/faz-10/02b-uyari-epostasi.md | tamam |
| 02c-durum-ve-tercih-ekranlari | steps/faz-10/02c-durum-ve-tercih-ekranlari.md | tamam |
| 03-firma-sunucusuna-tasima-kilavuzu | steps/faz-10/03-firma-sunucusuna-tasima-kilavuzu.md | tamam |
