# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-10/02-izleme-ve-uyari (HATIRLAT: gerçek kimlik sağlayıcı seçimi ve kaydı kullanıcıda — şimdilik sahte sağlayıcı; pilot sunucu/alan adı, SMTP, onay limitleri, uzak yedek; vitrin onayı D-085) (pilot kurulum için kullanıcıdan bekleniyor: sunucu/alan adı, SMTP, pilot onay limitleri, uzak yedek hedefi; vitrin onayı D-085)
**Rapor sayacı:** 1/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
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
| 10 | Ops+ | 3 | aktif |
| 11 | Assistant | 4 | bekliyor |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 10 — Ops+

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-sso-oidc | steps/faz-10/01-sso-oidc.md | tamam |
| 02-izleme-ve-uyari | steps/faz-10/02-izleme-ve-uyari.md | bekliyor |
| 03-firma-sunucusuna-tasima-kilavuzu | steps/faz-10/03-firma-sunucusuna-tasima-kilavuzu.md | bekliyor |

## Devir notları (son 3)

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

### 05a-ek-is-teminat-kesin-hesap-api — tamam (52040a9)
- Ne var: calc/closeout.py (`final_account`, `releasable`, `total_extra_work`); contract/closeout.py (EKI/TIA/KHS oluştur/gönder, `get_closeout`, vetolar); göç 0026; `PaymentKind.RETENTION` + finance `on_release_cancelled`
- Sonraki adımın kullanacağı: `GET /contract/contracts/{id}/closeout` (CloseoutOut), POST `.../extra-works|retention-releases|final-account`, `/extra-works|retention-releases|final-accounts/{id}/submit`
- Çalıştır: uv run pytest -q tests/integration/test_contract_closeout.py
- Karar: D-127 (kapanış belgeleri, "kapandı" türetilir); rapor sayacı 4/4 — rapor 05b faz sonu raporuyla birleşir
- Açık/sorun: yeni belge türlerinde web_path yok (05b sözleşme sayfasına bağlar); hata kodları `contract_closed|not_approved|open_items|release_exceeds` i18n'i 05b'de

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
