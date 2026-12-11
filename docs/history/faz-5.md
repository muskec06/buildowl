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
