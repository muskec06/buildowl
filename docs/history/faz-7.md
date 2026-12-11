# Faz 7 — Cost: eski devir notları

### 01-butce — tamam (e92f1c4)
- Ne var: modül `cost` (manifest: belge türü `cost.budget` BTC, izinler `cost.read`, `cost.budget.write|approve`); tablolar `cost_budget` (`revision_of`), `cost_budget_line` (gider türü başına tek, tutar KDV hariç) göç 0019; calc `cost.py` (`budget_amount`, `budget_total`, `rollup`); servis `create/get/update/submit_budget`, `current_budget`, `list_budgets` (`BudgetInProgress`, `StaleRevision`, `DuplicateCostCode`); uçlar `/api/v1/cost/budgets[/{id}[/submit]]`, `GET /cost/budget?project_id=`
- Sonraki adımın kullanacağı: `service.current_budget(...) -> BudgetState` (satırlar, toplam, ağaç toplamları), `calc.cost.rollup`; i18n `cost.title`, `cost.doc.budget`
- Çalıştır: uv run pytest -q buildowl/modules/cost tests/calc/test_cost.py
- Karar: D-114
- Açık/sorun: menü yok (ekranlar 04); Excel'den bütçe aktarma yok
