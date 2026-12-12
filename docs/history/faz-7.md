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

### 03-proje-maliyet-ozeti — tamam (323d0a1)
- Ne var: calc `cost.py` (`CostFigures`, `SourceLine`, `CostSource`, `cost_figures`, `rollup_figures`, `remaining_commitment`, `split`); sağlayıcılar `cost.sources` (contract `cost_sources`, procurement `cost_sources`) ve `cost.paid` (finance `cost_paid`); cost `project_cost` → `ProjectCost` (own, rolled, unassigned, totals, sources); uç `GET /api/v1/cost/summary?project_id=` (`ProjectCostOut`: satırlar kod sırasında `parent_id` ile ağaç); `tests/integration/test_cost_summary.py` (elle hesaplanan rakamlar)
- Sonraki adımın kullanacağı: `ProjectCostOut` (rows[].own/total, unassigned, totals, sources), `/cost/budgets`, `/cost/expenses`, `/cost/budget`
- Çalıştır: uv run pytest -q tests/integration/test_cost_summary.py tests/calc/test_cost.py
- Karar: D-116
- Açık/sorun: Excel dışa aktarma 04'e taşındı (adım dosyası güncellendi); nakit akışına sipariş/gider satırı yok

### 04a-maliyet-ekranlari — tamam (076b5ac)
- Ne var: menü "Maliyet" `/cost` (order 27), "Giderler" `/cost/expenses` (28); web `modules/cost`: `Summary` (`useProjectCost`; Stat kutuları, gider türü ağacı, gider türü yok/toplam satırı, taahhütler tablosu), `BudgetList`, `BudgetForm` (`NewBudget` güncel bütçeden revizyon, `BudgetEdit`, `useBudget`, `useCurrentBudget`; tüm gider türleri tutar tablosu), `BudgetDetail` (ağaç toplamları), `ExpenseList`, `ExpenseForm` (`NewExpense`, `ExpenseEdit`, `useExpense`), `ExpenseDetail`, `parts` (`treeOrder`, `useCodeTree`, `indent`, `VAT_RATES`); i18n `cost.*`, `budget.*`, `expense.*`; `cost.test.tsx`
- Sonraki adımın kullanacağı: `useProjectCost(projectId)`, i18n `cost.figure.*`; özet ekranına "Excel indir" (04b)
- Çalıştır: cd apps/web && pnpm test -- cost
- Açık/sorun: 04 ikiye bölündü (pano/Excel/e2e/kapanış 04b); ekranlar gerçek tarayıcıda e2e ile 04b'de doğrulanacak

## Faz 7 — Cost

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-butce | steps/faz-7/01-butce.md | tamam |
| 02-sozlesmesiz-gider | steps/faz-7/02-sozlesmesiz-gider.md | tamam |
| 03-proje-maliyet-ozeti | steps/faz-7/03-proje-maliyet-ozeti.md | tamam |
| 04a-maliyet-ekranlari | steps/faz-7/04a-maliyet-ekranlari.md | tamam |
| 04b-maliyet-panosu-kapanis | steps/faz-7/04b-maliyet-panosu-kapanis.md | tamam |
