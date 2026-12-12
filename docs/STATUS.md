# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-10/01-sso-oidc (kimlik sağlayıcı seçimi kullanıcıya sorulur; adım sahte sağlayıcıyla biter) (pilot kurulum için kullanıcıdan bekleniyor: sunucu/alan adı, SMTP, pilot onay limitleri, uzak yedek hedefi; vitrin onayı D-085)
**Rapor sayacı:** 0/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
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
| 01-sso-oidc | steps/faz-10/01-sso-oidc.md | bekliyor |
| 02-izleme-ve-uyari | steps/faz-10/02-izleme-ve-uyari.md | bekliyor |
| 03-firma-sunucusuna-tasima-kilavuzu | steps/faz-10/03-firma-sunucusuna-tasima-kilavuzu.md | bekliyor |

## Devir notları (son 3)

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

### 04b-is-plani-ice-aktarma-ekrani — tamam (f9749f0)
- Ne var: web `modules/schedule/ImportScreen.tsx` (`/schedule/import`: XML seç → önizleme (sayılar, tür/kod/ad/işlem/hata tablosu, döngü uyarısı) → Uygula → `/schedule`); iş programında "İçe aktar" düğmesi; `schedule_import_*` hata metinleri; e2e örnek XML aktarımı
- Sonraki adımın kullanacağı: yok (05 contract modülünde)
- Çalıştır: cd apps/web && pnpm vitest run src/modules/schedule ; bash scripts/e2e.sh
- Karar: yok (D-126 uygulandı)
- Açık/sorun: içe aktarma ekranı `schedule.write` + `core.structure.write` ister (editor, admin)

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
