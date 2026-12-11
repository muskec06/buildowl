# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-5/04c-uctan-uca-kapanis (pilot kurulum için kullanıcıdan bekleniyor: sunucu/alan adı, SMTP, pilot onay limitleri, uzak yedek hedefi; vitrin onayı D-085)
**Rapor sayacı:** 1/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-09-faz-5-ara.md
**Tamamlanan fazlar:** Faz 0, Faz 1, Faz 2, Faz 3, Faz 4 (2026-12-09)

## Fazlar

| Faz | Ad | Adım | Durum |
| --- | --- | --- | --- |
| 0 | Temel | 6 | tamam |
| 1 | Platform | 5 | tamam |
| 2 | Contract API | 3 | tamam |
| 3 | Web temel | 11 | tamam |
| 4 | Pilot kurulum | 3 | tamam |
| 5 | Finance | 6 | aktif |
| 6 | Procurement + Supplier | 5 | bekliyor |
| 7 | Cost | 4 | bekliyor |
| 8 | Site + mobil | 5 | bekliyor |
| 9 | Schedule + Contract+ | 5 | bekliyor |
| 10 | Ops+ | 3 | bekliyor |
| 11 | Assistant | 4 | bekliyor |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 5 — Finance

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-odeme-dagitim | steps/faz-5/01-odeme-dagitim.md | tamam |
| 02-cek | steps/faz-5/02-cek.md | tamam |
| 03-nakit-akisi | steps/faz-5/03-nakit-akisi.md | tamam |
| 04a-odeme-ekranlari | steps/faz-5/04a-odeme-ekranlari.md | tamam |
| 04b-cek-ekranlari | steps/faz-5/04b-cek-ekranlari.md | tamam |
| 04c-uctan-uca-kapanis | steps/faz-5/04c-uctan-uca-kapanis.md | bekliyor |

## Devir notları (son 3)

### 04b-cek-ekranlari — tamam (290187f)
- Ne var: web finance `ChequeList` (yön/durum/vade/vadesi geçen süzgeci), `ChequeForm.NewCheque` (+ `useChequePayments`), `ChequeDetail` (durum geçmişi, sonraki durum düğmeleri, ciroda alan firma + ödeme), `parts.ChequeStatusBadge`, `sections.ContractPayments`; `app/slots.tsx` (`Slot`, `SectionProps`) + `MODULE_SECTIONS`; sözleşme ayrıntısında `<Slot name="contract.detail">`; API ödeme listesine `contract_id` süzgeci; menü "Çekler"
- Sonraki adımın kullanacağı: rotalar `/finance`, `/finance/payments/:id`, `/finance/cheques[/new|/:id]`; `finance.test.tsx` fetch kalıbı
- Çalıştır: cd apps/web && pnpm test -- finance
- Karar: D-107
- Açık/sorun: çek formunda firma seçimi (Radix Select) vitest'te seçilemiyor → kayıt akışı e2e'de (04c); 04b ikiye bölündü, e2e + faz kapanışı 04c

### 04a-odeme-ekranlari — tamam (9a370c5)
- Ne var: web `modules/finance` (`PaymentList`, `PaymentForm` → `NewPayment`/`PaymentEdit` dağıtım tablosu + "Kalanı yaz", `PaymentDetail`, `widgets.CashFlow`, `parts.targetLabel`), menü `/finance`; API `GET /api/v1/finance/targets` (contract sağlayıcısı `finance.open_targets`), dağıtım çıktısında sözleşme no/dönem/hakediş no; design `sumMoney`
- Sonraki adımın kullanacağı: `MODULE_SCREENS.finance` + `routes.tsx` (çek rotaları eklenecek), `parts.tsx`, `finance.test.tsx` fetch kalıbı
- Çalıştır: cd apps/web && pnpm test -- finance
- Karar: D-106
- Açık/sorun: Excel ödeme aktarımı hâlâ kararsız; e2e 04c'de

### 03-nakit-akisi — tamam (fe9e340)
- Ne var: calc `cashflow.py` (`CashItem`, `CashKind`, `cash_flow`, `month_end`); finance `cashflow.py` (`cash_items`, `open_debt`, `project_cash_flow`, `to_xlsx`), uçlar `/api/v1/finance/cash-flow`, `/cash-flow.xlsx` (`project_id`, `date_from`, `date_to`, `lang`); contract sağlayıcısı `claim_payables`; pano bileşeni `finance.cashflow` (manifest; web bileşeni 04'te); finance i18n kataloğu
- Sonraki adımın kullanacağı: `CashFlowOut` (aylar: paid/scheduled/total/cumulative, open_debt), i18n `finance.cashflow.*`, `widget.finance.cashflow`; `tests/integration/conftest.py` (`env`, `payment_input`, `approve`)
- Çalıştır: uv run pytest -q tests/integration tests/calc/test_cashflow.py
- Karar: D-105
- Açık/sorun: gelir tarafı yok (kapsam dışı); çek ödeme günü vade sayılır (gerçek tahsil günü değil)

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
