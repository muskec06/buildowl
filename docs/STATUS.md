# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-3/05-hakedis (vitrin onayı bekleniyor, D-085)
**Rapor sayacı:** 2/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-09-faz-3-ara.md
**Tamamlanan fazlar:** Faz 0, Faz 1, Faz 2 (2026-12-09)

## Fazlar

| Faz | Ad | Adım | Durum |
| --- | --- | --- | --- |
| 0 | Temel | 6 | tamam |
| 1 | Platform | 5 | tamam |
| 2 | Contract API | 3 | tamam |
| 3 | Web temel | 7 | aktif |
| 4 | Pilot kurulum | 3 | bekliyor |
| 5 | Finance | 4 | bekliyor |
| 6 | Procurement + Supplier | 5 | bekliyor |
| 7 | Cost | 4 | bekliyor |
| 8 | Site + mobil | 5 | bekliyor |
| 9 | Schedule + Contract+ | 5 | bekliyor |
| 10 | Ops+ | 3 | bekliyor |
| 11 | Assistant | 4 | bekliyor |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 3 — Web temel

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-tasarim-sistemi | steps/faz-3/01-tasarim-sistemi.md | tamam (onay bekliyor) |
| 02-kabuk | steps/faz-3/02-kabuk.md | tamam |
| 03a-liste-altyapisi | steps/faz-3/03a-liste-altyapisi.md | tamam |
| 03b-form-belge-basligi | steps/faz-3/03b-form-belge-basligi.md | tamam |
| 04a-sozlesme-liste-ayrinti | steps/faz-3/04a-sozlesme-liste-ayrinti.md | tamam |
| 04b-sozlesme-formu | steps/faz-3/04b-sozlesme-formu.md | tamam |
| 05-hakedis | steps/faz-3/05-hakedis.md | bekliyor |
| 06-ozet-panosu | steps/faz-3/06-ozet-panosu.md | bekliyor |
| 07-excel-disa-aktarma | steps/faz-3/07-excel-disa-aktarma.md | bekliyor |

## Devir notları (son 3)

### 04b-sozlesme-formu — tamam (3a9d4e6)
- Ne var: modules/contract/ContractForm (`mode` create/edit/correct; `fromContract`, `toBody`, `changed`), rotalar `/contract/new`, `/:id/edit`, `/:id/correct`; `DocumentHeader.onCorrectPage` + görünümde `direct`; format `shiftDecimal`; `MoneyInput.minPlaces`; `useForm.serverPrefix`; `useProject().can`; kabuk `permissions` (org + proje); e2e/contract.e2e.mjs
- Sonraki adımın kullanacağı: hakediş formu aynı kalıp (useForm + MoneyInput + `changed` diff); önizleme ucu `/contracts/{id}/claims/preview`
- Çalıştır: bash scripts/e2e.sh (2 senaryo, 12 kontrol)
- Karar: D-094
- Açık/sorun: taraf (firma) yönetim ekranı yok — e2e firmayı SQL ile ekliyor; vitrin onayı

### 04a-sozlesme-liste-ayrinti — tamam (d09f4b7)
- Ne var: web modules/contract (`ContractList` süzgeç + kayıtlı görünüm, `ContractDetail` belge başlığı + özet + uyarılar + hakediş tablosu + bağlam paneli, `routes.tsx`), `modules/index.ts` `MODULE_SCREENS`, app/reference (`useParties`, `useCostCodes`); çekirdek `core/api/reference.py` (`/parties`, `/cost-codes`); `TableViewState.params`
- Sonraki adımın kullanacağı: rota ekleme `modules/contract/routes.tsx`; ayrıntı sorgu anahtarı `["document-owner","contract",id]`; `DocumentHeader` `onEdit/onCorrect` henüz bağlı değil
- Çalıştır: cd apps/web && pnpm test ; uv run pytest -q tests/db/test_reference_api.py
- Karar: D-093
- Açık/sorun: vitrin kullanıcı onayı

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
