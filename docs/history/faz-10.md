# Faz 10 — devir notu arşivi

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
