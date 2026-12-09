# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-1/02-belge-altyapisi
**Rapor sayacı:** 1/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-09-faz-0-faz-sonu.md
**Tamamlanan fazlar:** Faz 0 (2026-12-09)

## Fazlar

| Faz | Ad | Adım | Durum |
| --- | --- | --- | --- |
| 0 | Temel | 6 | tamam |
| 1 | Platform | 5 | aktif |
| 2 | Contract API | 3 | bekliyor |
| 3 | Web temel | 7 | bekliyor |
| 4 | Pilot kurulum | 3 | bekliyor |
| 5 | Finance | 4 | bekliyor |
| 6 | Procurement + Supplier | 5 | bekliyor |
| 7 | Cost | 4 | bekliyor |
| 8 | Site + mobil | 5 | bekliyor |
| 9 | Schedule + Contract+ | 5 | bekliyor |
| 10 | Ops+ | 3 | bekliyor |
| 11 | Assistant | 4 | bekliyor |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 1 — Platform

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-kimlik-rol | steps/faz-1/01-kimlik-rol.md | tamam |
| 02-belge-altyapisi | steps/faz-1/02-belge-altyapisi.md | bekliyor |
| 03-dosya-deposu | steps/faz-1/03-dosya-deposu.md | bekliyor |
| 04-onay-akisi | steps/faz-1/04-onay-akisi.md | bekliyor |
| 05-bildirim | steps/faz-1/05-bildirim.md | bekliyor |

## Devir notları (son 3)

### 01-kimlik-rol — tamam (339d3e9)
- Ne var: core/auth/ (passwords, totp, tokens, provider: `LocalAuthProvider`, `AuthProvider`), core/permissions.py (`load_context`, `mask_amounts`, `AMOUNT`, `CORE_PERMISSIONS`), core/api/ (deps: `SessionDep`, `UserDep`, `ContextDep`; auth router), buildowl/app.py (`create_app`), core/users.py (`create_user`); göç 0004
- Sonraki adımın kullanacağı: servislerde `require(ctx, ...)`; HTTP'de `ContextDep`; tutar alanları `Annotated[Decimal | None, AMOUNT]` + `mask_amounts`; açık denetim için `record_event`
- Çalıştır: BUILDOWL_COOKIE_SECURE=0 uv run buildowl api (önce create-user)
- Karar: D-047..D-052
- Açık/sorun: modül API yönlendirmesi manifestten yok (Faz 2); TOTP sırrı şifresiz (D-052); GitHub Actions faturalandırma

### 06-excel-ice-aktarma — tamam (da000c7)
- Ne var: modules/contract/xlsx_import.py (`COLUMNS`, `read_workbook`, `import_workbook`, `ImportReport`), cli `import-xlsx --org --project --dry-run`, core/text.py (`tr_upper`, `normalize_key`); Faz 0 faz-sonu raporu
- Sonraki adımın kullanacağı: core/context.py `ServiceContext` girişten doldurulacak (şimdi CLI/test elle kuruyor); izin adları manifestlerde, rol izinleri core_role_permission'da (tohum yazar)
- Çalıştır: uv run buildowl import-xlsx examples/Sozlesme_Takip_Basit_Ornek_Veri.xlsx --dry-run
- Karar: D-042..D-046 (D-023 gerekçesi düzeltildi)
- Açık/sorun: ödenen avans/ÖDEME GİRİŞİ Faz 5'te; GitHub Actions faturalandırma nedeniyle çalışmıyor

### 05-contract-sema — tamam (7b4d316)
- Ne var: modules/contract/models.py (`Contract`, `Claim`), schemas.py (`ContractCreate`, `ClaimCreate`, `ContractSummaryOut`), service.py (`create_contract`, `record_claim`, `list_claims`, `contract_summary`, `claim_rates`), events.py; core/context.py (`ServiceContext`, `require`, `check_org`), core/parameters.py; göç 0003
- Sonraki adımın kullanacağı: içe aktarma servis fonksiyonlarıyla yazar (calc + denetim otomatik); Party/CostCode core'da; v2 okuma kalıbı tests/golden/v2_workbook.py; ödemeler için henüz tablo yok (D-040)
- Çalıştır: uv run pytest -q buildowl/modules
- Karar: D-036..D-041; DB fixture'ları kök conftest.py → tests/db/fixtures.py
- Açık/sorun: belge durumu/numara (Faz 1) yok; GitHub Actions faturalandırma nedeniyle çalışmıyor

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
