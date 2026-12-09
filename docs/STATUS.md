# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-5/04-ekranlar (pilot kurulum için kullanıcıdan bekleniyor: sunucu/alan adı, SMTP, pilot onay limitleri, uzak yedek hedefi; vitrin onayı D-085)
**Rapor sayacı:** 3/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-09-faz-4-faz-sonu.md
**Tamamlanan fazlar:** Faz 0, Faz 1, Faz 2, Faz 3, Faz 4 (2026-12-09)

## Fazlar

| Faz | Ad | Adım | Durum |
| --- | --- | --- | --- |
| 0 | Temel | 6 | tamam |
| 1 | Platform | 5 | tamam |
| 2 | Contract API | 3 | tamam |
| 3 | Web temel | 11 | tamam |
| 4 | Pilot kurulum | 3 | tamam |
| 5 | Finance | 4 | aktif |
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
| 04-ekranlar | steps/faz-5/04-ekranlar.md | bekliyor |

## Devir notları (son 3)

### 03-nakit-akisi — tamam (fe9e340)
- Ne var: calc `cashflow.py` (`CashItem`, `CashKind`, `cash_flow`, `month_end`); finance `cashflow.py` (`cash_items`, `open_debt`, `project_cash_flow`, `to_xlsx`), uçlar `/api/v1/finance/cash-flow`, `/cash-flow.xlsx` (`project_id`, `date_from`, `date_to`, `lang`); contract sağlayıcısı `claim_payables`; pano bileşeni `finance.cashflow` (manifest; web bileşeni 04'te); finance i18n kataloğu
- Sonraki adımın kullanacağı: `CashFlowOut` (aylar: paid/scheduled/total/cumulative, open_debt), i18n `finance.cashflow.*`, `widget.finance.cashflow`; `tests/integration/conftest.py` (`env`, `payment_input`, `approve`)
- Çalıştır: uv run pytest -q tests/integration tests/calc/test_cashflow.py
- Karar: D-105
- Açık/sorun: gelir tarafı yok (kapsam dışı); çek ödeme günü vade sayılır (gerçek tahsil günü değil)

### 02-cek — tamam (3b1fbef)
- Ne var: calc `cheque.py` (`ChequeDirection`, `ChequeStatus`, `TRANSITIONS`, `can_move`, `initial_status`, `is_overdue`); core `orgtime.local_today`; finance `cheques.py` (`create_cheque`, `move_cheque`, `get_cheque`, `list_cheques`, `overdue`), tablolar `finance_cheque`, `finance_cheque_event` (göç 0012), izin `finance.cheque.write`; uçlar `/api/v1/finance/cheques[/{id}[/status]]`
- Sonraki adımın kullanacağı: `Cheque.due_date/amount/status/direction`, `SETTLED`; ödemeler `finance_payment` + belge durumu (`service.LIVE`)
- Çalıştır: uv run pytest -q buildowl/modules/finance tests/calc/test_cheque.py
- Karar: D-104
- Açık/sorun: ödeme iptal edilince bağlı çek kendiliğinden değişmez (elle iade/durum); çek bilgisi düzenleme ucu yok (yanlış kayıt → iade)

### 01-odeme-dagitim — tamam (1b56f8e)
- Ne var: core `providers.gather` + manifest `provides`/`Provider`; calc `payment.py` (`PaymentMethod`, `PaymentTarget`, `ALLOCATABLE`, `unallocated`, `target_open`); finance modülü (tablolar `finance_payment`, `finance_allocation`, göç 0011; servis `create/get/update/submit_payment`, `list_payments`, `allocation_status`, `contract_payments`, vetolar; uçlar `/api/v1/finance/payments[/{id}[/submit]]`); contract `payments_by_contract`, sağlayıcı `payment_targets`
- Sonraki adımın kullanacağı: `PaymentMethod.CHEQUE` ödeme ↔ çek bağı; `service.PAYMENT_DOC`, `LIVE`; `tests/integration/` (iki modül birlikte)
- Çalıştır: uv run pytest -q tests/integration buildowl/modules/finance
- Karar: D-103
- Açık/sorun: Excel'deki ödeme girişleri (ödenen avans, ÖDEME GİRİŞİ) henüz aktarılmıyor → ayrı adım/04'te karar; ödeme düzeltme ucu yok (iptal + yeni ödeme); finance menüsü 04'te

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
