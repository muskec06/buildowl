# Faz 7 — Cost: eski devir notları

### 01-butce — tamam (e92f1c4)
- Ne var: modül `cost` (manifest: belge türü `cost.budget` BTC, izinler `cost.read`, `cost.budget.write|approve`); tablolar `cost_budget` (`revision_of`), `cost_budget_line` (gider türü başına tek, tutar KDV hariç) göç 0019; calc `cost.py` (`budget_amount`, `budget_total`, `rollup`); servis `create/get/update/submit_budget`, `current_budget`, `list_budgets` (`BudgetInProgress`, `StaleRevision`, `DuplicateCostCode`); uçlar `/api/v1/cost/budgets[/{id}[/submit]]`, `GET /cost/budget?project_id=`
- Sonraki adımın kullanacağı: `service.current_budget(...) -> BudgetState` (satırlar, toplam, ağaç toplamları), `calc.cost.rollup`; i18n `cost.title`, `cost.doc.budget`
- Çalıştır: uv run pytest -q buildowl/modules/cost tests/calc/test_cost.py
- Karar: D-114
- Açık/sorun: menü yok (ekranlar 04); Excel'den bütçe aktarma yok

### 02-sozlesmesiz-gider — tamam (73998fb)
- Ne var: cost `cost_expense` (göç 0020), belge türü `cost.expense` GDR, izinler `cost.expense.write|approve`; servis `create/get/update/submit_expense`, `list_expenses`, `expense_total`; sağlayıcılar `finance.payment_targets|open_targets` (`PaymentKind.EXPENSE`, `PaymentTarget.expense_no`); calc `expense_amount`; finance `on_expense_cancelled` vetosu, `TargetKind` "expense", dağıtım kısıtı `contract_for_contract_kinds`; web `targetLabel` gider; `tests/integration/test_cost_expense_payments.py`
- Sonraki adımın kullanacağı: `service.expense_total(e)`, onaylı giderler (gerçekleşen = taahhüt), `current_budget`; finance `Allocation.kind == "expense"` ödenenler
- Çalıştır: uv run pytest -q buildowl/modules/cost tests/integration/test_cost_expense_payments.py
- Karar: D-115
- Açık/sorun: finance `Cheque` modelinde yanlışlıkla duran dağıtım kısıtı kaldırıldı (veritabanında yoktu); nakit akışı gider ödemelerini ayrı satırda göstermiyor

## Faz 7 — Cost

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-butce | steps/faz-7/01-butce.md | tamam |
| 02-sozlesmesiz-gider | steps/faz-7/02-sozlesmesiz-gider.md | tamam |
| 03-proje-maliyet-ozeti | steps/faz-7/03-proje-maliyet-ozeti.md | tamam |
| 04a-maliyet-ekranlari | steps/faz-7/04a-maliyet-ekranlari.md | tamam |
| 04b-maliyet-panosu-kapanis | steps/faz-7/04b-maliyet-panosu-kapanis.md | tamam |
