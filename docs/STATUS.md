# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-7/02-sozlesmesiz-gider (pilot kurulum için kullanıcıdan bekleniyor: sunucu/alan adı, SMTP, pilot onay limitleri, uzak yedek hedefi; vitrin onayı D-085)
**Rapor sayacı:** 1/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-11-faz-6-faz-sonu.md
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
| 7 | Cost | 4 | aktif |
| 8 | Site + mobil | 5 | bekliyor |
| 9 | Schedule + Contract+ | 5 | bekliyor |
| 10 | Ops+ | 3 | bekliyor |
| 11 | Assistant | 4 | bekliyor |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 7 — Cost

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-butce | steps/faz-7/01-butce.md | tamam |
| 02-sozlesmesiz-gider | steps/faz-7/02-sozlesmesiz-gider.md | bekliyor |
| 03-proje-maliyet-ozeti | steps/faz-7/03-proje-maliyet-ozeti.md | bekliyor |
| 04-maliyet-panosu | steps/faz-7/04-maliyet-panosu.md | bekliyor |

## Devir notları (son 3)

### 01-butce — tamam (e92f1c4)
- Ne var: modül `cost` (manifest: belge türü `cost.budget` BTC, izinler `cost.read`, `cost.budget.write|approve`); tablolar `cost_budget` (`revision_of`), `cost_budget_line` (gider türü başına tek, tutar KDV hariç) göç 0019; calc `cost.py` (`budget_amount`, `budget_total`, `rollup`); servis `create/get/update/submit_budget`, `current_budget`, `list_budgets` (`BudgetInProgress`, `StaleRevision`, `DuplicateCostCode`); uçlar `/api/v1/cost/budgets[/{id}[/submit]]`, `GET /cost/budget?project_id=`
- Sonraki adımın kullanacağı: `service.current_budget(...) -> BudgetState` (satırlar, toplam, ağaç toplamları), `calc.cost.rollup`; i18n `cost.title`, `cost.doc.budget`
- Çalıştır: uv run pytest -q buildowl/modules/cost tests/calc/test_cost.py
- Karar: D-114
- Açık/sorun: menü yok (ekranlar 04); Excel'den bütçe aktarma yok

### 05b-faz-kapanisi — tamam (2ab80a6)
- Ne var: docs/reports/2026-12-11-faz-6-faz-sonu.md; Faz 7 adım dosyaları docs/steps/faz-7/ (01-butce, 02-sozlesmesiz-gider, 03-proje-maliyet-ozeti, 04-maliyet-panosu); Faz 6 tablosu ve eski notlar docs/history/faz-6.md
- Sonraki adımın kullanacağı: `new-module cost`; maliyet girdileri contract (güncel bedel, brüt hakediş), procurement (`order_total`, teslimler, `procurement.delivery.recorded`), finance ödemeleri — sağlayıcılarla (D-103)
- Çalıştır: bash scripts/e2e.sh
- Açık/sorun: pilot kurulum bilgileri ve vitrin onayı (D-085) kullanıcıdan bekleniyor

### 05a-tedarikci-degerlendirme — tamam (3c5aef4)
- Ne var: calc `supplier.py` (`score`, `average`, `overall_average`, `criterion_averages`, `OrderDelivery`, `days_late`, `delivery_record`); supplier `supplier_evaluation` (göç 0018; puanlar JSONB, isteğe bağlı core belge, değerlendiren), izin `supplier.evaluate`, ölçütler kuruluş parametresi `supplier.criteria` (yoksa quality,time,price,communication; etiket i18n `supplier.criterion.<kod>`), uçlar `GET|POST /supplier/suppliers/{id}/evaluations`, `DELETE /supplier/evaluations/{id}`; procurement sağlayıcısı `supplier.order_deliveries` (teslim performansı); web `supplier/Evaluations` (puan özeti, teslim performansı, geçmiş, değerlendirme formu); e2e değerlendirme
- Sonraki adımın kullanacağı: faz kapanışı için tüm devir notları; Faz 7 girdileri: `procurement.delivery.recorded`, `service.order_total`, finance `contract.payments`
- Çalıştır: uv run pytest -q buildowl/modules/supplier tests/integration/test_supplier_delivery_record.py
- Karar: D-113
- Açık/sorun: değerlendirmede belge seçici ekranda yok (API alır); 05 ikiye bölündü, faz kapanışı 05b

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
