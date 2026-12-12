# Faz 9 — devir notu arşivi

### 01b-aktiviteler — tamam (579b237)
- Ne var: calc `schedule.py` (`Calendar` iş günü + tatil + cumartesi, `schedule` ileri/geri hesap, `topological_order`, `CycleError`); modül `schedule` (göç 0025: `schedule_plan`, `schedule_activity`, `schedule_dependency`); `service.py` her yazmada projeyi yeniden hesaplar; hata `schedule_cycle`, `schedule_duplicate_dependency`, `schedule_actual_dates`
- Sonraki adımın kullanacağı: `GET /api/v1/schedule/plan?project_id=` (`PlanOut`: takvim, finish_date, can_write, activities[planned/baseline/actual, total_float, critical], dependencies), `PUT /schedule/plan`, `POST /schedule/plan/baseline?project_id=`, `POST/PATCH/DELETE /schedule/activities`, `POST/DELETE /schedule/dependencies`
- Çalıştır: uv run pytest -q tests/calc/test_schedule.py buildowl/modules/schedule
- Karar: D-124
- Açık/sorun: menü ve ekran yok (02b ekler, `schedule.menu` i18n ile); izinler için `uv run buildowl seed`

### 01a-proje-yapisi — tamam (cb66654)
- Ne var: core `structure.py` (`create/update/delete_location`, `create/update/delete_work_item`; hata `duplicate_code`, `invalid_parent`, `in_use`, `invalid_reference`), izin `core.structure.write`; uçlar `POST /projects/{id}/locations|work-items`, `PATCH/DELETE /locations/{id}`, `/work-items/{id}`; `WorkItemOut` artık quantity, weight, cost_code_id, location_id; web `app/structure/ProjectStructure.tsx` (`/structure`, `treeRows`); e2e iş kalemlerini ekrandan girer (e2e.sh psql kalktı)
- Sonraki adımın kullanacağı: `GET /api/v1/projects/{id}/work-items` (aktivite → iş kalemi bağı), `structure.InUse` deseni (RESTRICT → `in_use`)
- Çalıştır: uv run pytest -q tests/db/test_structure_api.py
- Karar: D-123
- Açık/sorun: mevcut kurulumlarda yeni izin için `uv run buildowl seed` yeniden çalıştırılmalı (tekrar çalıştırılabilir)

