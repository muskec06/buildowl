# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-10/02b-uyari-epostasi-ve-durum-ekrani (HATIRLAT: gerçek kimlik sağlayıcı seçimi ve kaydı kullanıcıda — şimdilik sahte sağlayıcı; pilot sunucu/alan adı, SMTP, onay limitleri, uzak yedek; vitrin onayı D-085) (pilot kurulum için kullanıcıdan bekleniyor: sunucu/alan adı, SMTP, pilot onay limitleri, uzak yedek hedefi; vitrin onayı D-085)
**Rapor sayacı:** 2/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-12-faz-9-faz-sonu.md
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
| 10 | Ops+ | 4 | aktif |
| 11 | Assistant | 4 | bekliyor |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 10 — Ops+

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-sso-oidc | steps/faz-10/01-sso-oidc.md | tamam |
| 02a-izleme-api | steps/faz-10/02a-izleme-api.md | tamam |
| 02b-uyari-epostasi-ve-durum-ekrani | steps/faz-10/02b-uyari-epostasi-ve-durum-ekrani.md | bekliyor |
| 03-firma-sunucusuna-tasima-kilavuzu | steps/faz-10/03-firma-sunucusuna-tasima-kilavuzu.md | bekliyor |

## Devir notları (son 3)

### 02a-izleme-api — tamam (bc35b94)
- Ne var: core/ops.py (collect, evaluate, check, alert, record_error, prune_errors, latest_backup), core/api/observe.py (X-Request-ID, JSON log), core/api/admin.py (GET /admin/status), core_request_error (0027), /health DB'ye bakar (503)
- Sonraki adımın kullanacağı: GET /api/v1/admin/status → SystemStatusOut; ops.alert bildirimi (24 saatte bir); izin core.system.read (admin)
- Çalıştır: uv run buildowl ops-check [--alert] (çıkış 0/1/2)
- Karar: D-129 (eşikler ops.* parametresi; compose'da saatlik ops servisi + log döndürme)
- Açık/sorun: e-posta kanalı ve durum ekranı 02b'de; KURULUM güncellemesi 02b'de

### 01-sso-oidc — tamam (8e7ad3c)
- Ne var: core/auth/oidc.py (`Settings.from_env`, `discover`, `authorization_url`, `flow_cookie`/`read_flow`, `exchange`, `verify_id_token`, `sign_in`); uçlar `GET /auth/oidc/config|start|callback`; config `public_url`, `oidc_settings`; giriş ekranında sağlayıcı düğmesi + `?sso_error`; tests/fake_oidc.py (pytest MockTransport + e2e sunucusu :8099); e2e `sso.e2e.mjs`; KURULUM.md "Tek oturum açma"
- Sonraki adımın kullanacağı: denetim kaydı `login`/`login_failed` (`changes.method`), `config.public_url()`; e2e.sh yan süreç deseni (fake_oidc)
- Çalıştır: uv run pytest -q tests/db/test_oidc.py
- Karar: D-128
- Açık/sorun: gerçek sağlayıcı (Entra/Google/Keycloak) seçimi ve kaydı kullanıcıda — hatırlatılacak; e2e'de "Giriş yap" seçicileri `exact` oldu

### 05b-kapanis-ekranlari-faz-sonu — tamam (4924edb)
- Ne var: web `modules/contract/closeout.tsx` (`CloseoutSection`, `CloseoutDialog`, `FinalAccountFigures`, `useCloseout`, `useRefreshCloseout`), `CloseoutRecord.tsx` (`/contract/closeout/:entityId`, belge başlığı + gönder); `GET /contract/closeout-records/{entity_id}`; web_path üç türde; e2e `contract-closeout.e2e.mjs`; Faz 9 raporu, Faz 10 adım dosyaları
- Sonraki adımın kullanacağı: `core/auth/provider.py` (`AuthProvider`), giriş ekranı; e2e kullanıcıları scripts/e2e.sh
- Çalıştır: bash scripts/e2e.sh
- Karar: yok (D-127 uygulandı); canlı kesin hesapta "Hakediş ekle" gizlenir
- Açık/sorun: kesin hesap onay beklerken gelen ödeme rakama girmez (gönderimde hesaplanır)

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
