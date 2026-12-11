# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-7/04b-maliyet-panosu-kapanis (pilot kurulum için kullanıcıdan bekleniyor: sunucu/alan adı, SMTP, pilot onay limitleri, uzak yedek hedefi; vitrin onayı D-085)
**Rapor sayacı:** 0/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-11-faz-7-ara.md
**Tamamlanan fazlar:** Faz 0, Faz 1, Faz 2, Faz 3, Faz 4 (2026-12-09), Faz 5 (2026-12-11), Faz 6 (2026-12-11)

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
| 7 | Cost | 5 | aktif |
| 8 | Site + mobil | 5 | bekliyor |
| 9 | Schedule + Contract+ | 5 | bekliyor |
| 10 | Ops+ | 3 | bekliyor |
| 11 | Assistant | 4 | bekliyor |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 7 — Cost

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-butce | steps/faz-7/01-butce.md | tamam |
| 02-sozlesmesiz-gider | steps/faz-7/02-sozlesmesiz-gider.md | tamam |
| 03-proje-maliyet-ozeti | steps/faz-7/03-proje-maliyet-ozeti.md | tamam |
| 04a-maliyet-ekranlari | steps/faz-7/04a-maliyet-ekranlari.md | tamam |
| 04b-maliyet-panosu-kapanis | steps/faz-7/04b-maliyet-panosu-kapanis.md | bekliyor |

## Devir notları (son 3)

### 04a-maliyet-ekranlari — tamam (076b5ac)
- Ne var: menü "Maliyet" `/cost` (order 27), "Giderler" `/cost/expenses` (28); web `modules/cost`: `Summary` (`useProjectCost`; Stat kutuları, gider türü ağacı, gider türü yok/toplam satırı, taahhütler tablosu), `BudgetList`, `BudgetForm` (`NewBudget` güncel bütçeden revizyon, `BudgetEdit`, `useBudget`, `useCurrentBudget`; tüm gider türleri tutar tablosu), `BudgetDetail` (ağaç toplamları), `ExpenseList`, `ExpenseForm` (`NewExpense`, `ExpenseEdit`, `useExpense`), `ExpenseDetail`, `parts` (`treeOrder`, `useCodeTree`, `indent`, `VAT_RATES`); i18n `cost.*`, `budget.*`, `expense.*`; `cost.test.tsx`
- Sonraki adımın kullanacağı: `useProjectCost(projectId)`, i18n `cost.figure.*`; özet ekranına "Excel indir" (04b)
- Çalıştır: cd apps/web && pnpm test -- cost
- Açık/sorun: 04 ikiye bölündü (pano/Excel/e2e/kapanış 04b); ekranlar gerçek tarayıcıda e2e ile 04b'de doğrulanacak

### 03-proje-maliyet-ozeti — tamam (323d0a1)
- Ne var: calc `cost.py` (`CostFigures`, `SourceLine`, `CostSource`, `cost_figures`, `rollup_figures`, `remaining_commitment`, `split`); sağlayıcılar `cost.sources` (contract `cost_sources`, procurement `cost_sources`) ve `cost.paid` (finance `cost_paid`); cost `project_cost` → `ProjectCost` (own, rolled, unassigned, totals, sources); uç `GET /api/v1/cost/summary?project_id=` (`ProjectCostOut`: satırlar kod sırasında `parent_id` ile ağaç); `tests/integration/test_cost_summary.py` (elle hesaplanan rakamlar)
- Sonraki adımın kullanacağı: `ProjectCostOut` (rows[].own/total, unassigned, totals, sources), `/cost/budgets`, `/cost/expenses`, `/cost/budget`
- Çalıştır: uv run pytest -q tests/integration/test_cost_summary.py tests/calc/test_cost.py
- Karar: D-116
- Açık/sorun: Excel dışa aktarma 04'e taşındı (adım dosyası güncellendi); nakit akışına sipariş/gider satırı yok

### 02-sozlesmesiz-gider — tamam (73998fb)
- Ne var: cost `cost_expense` (göç 0020), belge türü `cost.expense` GDR, izinler `cost.expense.write|approve`; servis `create/get/update/submit_expense`, `list_expenses`, `expense_total`; sağlayıcılar `finance.payment_targets|open_targets` (`PaymentKind.EXPENSE`, `PaymentTarget.expense_no`); calc `expense_amount`; finance `on_expense_cancelled` vetosu, `TargetKind` "expense", dağıtım kısıtı `contract_for_contract_kinds`; web `targetLabel` gider; `tests/integration/test_cost_expense_payments.py`
- Sonraki adımın kullanacağı: `service.expense_total(e)`, onaylı giderler (gerçekleşen = taahhüt), `current_budget`; finance `Allocation.kind == "expense"` ödenenler
- Çalıştır: uv run pytest -q buildowl/modules/cost tests/integration/test_cost_expense_payments.py
- Karar: D-115
- Açık/sorun: finance `Cheque` modelinde yanlışlıkla duran dağıtım kısıtı kaldırıldı (veritabanında yoktu); nakit akışı gider ödemelerini ayrı satırda göstermiyor

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
