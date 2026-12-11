# Faz 5 — Finance: eski devir notları

### 01-odeme-dagitim — tamam (1b56f8e)
- Ne var: core `providers.gather` + manifest `provides`/`Provider`; calc `payment.py` (`PaymentMethod`, `PaymentTarget`, `ALLOCATABLE`, `unallocated`, `target_open`); finance modülü (tablolar `finance_payment`, `finance_allocation`, göç 0011; servis `create/get/update/submit_payment`, `list_payments`, `allocation_status`, `contract_payments`, vetolar; uçlar `/api/v1/finance/payments[/{id}[/submit]]`); contract `payments_by_contract`, sağlayıcı `payment_targets`
- Sonraki adımın kullanacağı: `PaymentMethod.CHEQUE` ödeme ↔ çek bağı; `service.PAYMENT_DOC`, `LIVE`; `tests/integration/` (iki modül birlikte)
- Çalıştır: uv run pytest -q tests/integration buildowl/modules/finance
- Karar: D-103
- Açık/sorun: Excel'deki ödeme girişleri (ödenen avans, ÖDEME GİRİŞİ) henüz aktarılmıyor → ayrı adım/04'te karar; ödeme düzeltme ucu yok (iptal + yeni ödeme); finance menüsü 04'te

### 02-cek — tamam (3b1fbef)
- Ne var: calc `cheque.py` (`ChequeDirection`, `ChequeStatus`, `TRANSITIONS`, `can_move`, `initial_status`, `is_overdue`); core `orgtime.local_today`; finance `cheques.py` (`create_cheque`, `move_cheque`, `get_cheque`, `list_cheques`, `overdue`), tablolar `finance_cheque`, `finance_cheque_event` (göç 0012), izin `finance.cheque.write`; uçlar `/api/v1/finance/cheques[/{id}[/status]]`
- Sonraki adımın kullanacağı: `Cheque.due_date/amount/status/direction`, `SETTLED`; ödemeler `finance_payment` + belge durumu (`service.LIVE`)
- Çalıştır: uv run pytest -q buildowl/modules/finance tests/calc/test_cheque.py
- Karar: D-104
- Açık/sorun: ödeme iptal edilince bağlı çek kendiliğinden değişmez (elle iade/durum); çek bilgisi düzenleme ucu yok (yanlış kayıt → iade)

### 03-nakit-akisi — tamam (fe9e340)
- Ne var: calc `cashflow.py` (`CashItem`, `CashKind`, `cash_flow`, `month_end`); finance `cashflow.py` (`cash_items`, `open_debt`, `project_cash_flow`, `to_xlsx`), uçlar `/api/v1/finance/cash-flow`, `/cash-flow.xlsx` (`project_id`, `date_from`, `date_to`, `lang`); contract sağlayıcısı `claim_payables`; pano bileşeni `finance.cashflow` (manifest; web bileşeni 04'te); finance i18n kataloğu
- Sonraki adımın kullanacağı: `CashFlowOut` (aylar: paid/scheduled/total/cumulative, open_debt), i18n `finance.cashflow.*`, `widget.finance.cashflow`; `tests/integration/conftest.py` (`env`, `payment_input`, `approve`)
- Çalıştır: uv run pytest -q tests/integration tests/calc/test_cashflow.py
- Karar: D-105
- Açık/sorun: gelir tarafı yok (kapsam dışı); çek ödeme günü vade sayılır (gerçek tahsil günü değil)

## Faz 5 — Finance

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-odeme-dagitim | steps/faz-5/01-odeme-dagitim.md | tamam |
| 02-cek | steps/faz-5/02-cek.md | tamam |
| 03-nakit-akisi | steps/faz-5/03-nakit-akisi.md | tamam |
| 04a-odeme-ekranlari | steps/faz-5/04a-odeme-ekranlari.md | tamam |
| 04b-cek-ekranlari | steps/faz-5/04b-cek-ekranlari.md | tamam |
| 04c-uctan-uca-kapanis | steps/faz-5/04c-uctan-uca-kapanis.md | tamam |

### 04a-odeme-ekranlari — tamam (9a370c5)
- Ne var: web `modules/finance` (`PaymentList`, `PaymentForm` → `NewPayment`/`PaymentEdit` dağıtım tablosu + "Kalanı yaz", `PaymentDetail`, `widgets.CashFlow`, `parts.targetLabel`), menü `/finance`; API `GET /api/v1/finance/targets` (contract sağlayıcısı `finance.open_targets`), dağıtım çıktısında sözleşme no/dönem/hakediş no; design `sumMoney`
- Sonraki adımın kullanacağı: `MODULE_SCREENS.finance` + `routes.tsx` (çek rotaları eklenecek), `parts.tsx`, `finance.test.tsx` fetch kalıbı
- Çalıştır: cd apps/web && pnpm test -- finance
- Karar: D-106
- Açık/sorun: Excel ödeme aktarımı hâlâ kararsız; e2e 04c'de

### 04b-cek-ekranlari — tamam (290187f)
- Ne var: web finance `ChequeList` (yön/durum/vade/vadesi geçen süzgeci), `ChequeForm.NewCheque` (+ `useChequePayments`), `ChequeDetail` (durum geçmişi, sonraki durum düğmeleri, ciroda alan firma + ödeme), `parts.ChequeStatusBadge`, `sections.ContractPayments`; `app/slots.tsx` (`Slot`, `SectionProps`) + `MODULE_SECTIONS`; sözleşme ayrıntısında `<Slot name="contract.detail">`; API ödeme listesine `contract_id` süzgeci; menü "Çekler"
- Sonraki adımın kullanacağı: rotalar `/finance`, `/finance/payments/:id`, `/finance/cheques[/new|/:id]`; `finance.test.tsx` fetch kalıbı
- Çalıştır: cd apps/web && pnpm test -- finance
- Karar: D-107
- Açık/sorun: çek formunda firma seçimi (Radix Select) vitest'te seçilemiyor → kayıt akışı e2e'de (04c); 04b ikiye bölündü, e2e + faz kapanışı 04c

### 04c-uctan-uca-kapanis — tamam (ac89771)
- Ne var: `apps/web/e2e/finance.e2e.mjs` (ödeme → dağıtım aşımı engeli → onaya gönder → başka kullanıcı onaylar → sözleşme ayrıntısında ödeme ve "Hakediş ödemeleri"; alınan çek → vadesi geçti → ödendi); Faz 5 raporu; Faz 6 adım dosyaları (`docs/steps/faz-6/`)
- Sonraki adımın kullanacağı: MODULE_GUIDE + `new-module`; sağlayıcı kalıbı (D-103), web yuvası (D-107), `tests/integration/conftest.py`
- Çalıştır: bash scripts/e2e.sh
- Açık/sorun: e2e dosyaları alfabetik sırayla birbirine bağlı (contract → dashboard → finance)
