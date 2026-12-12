# Faz 9 — devir notu arşivi

### 01a-proje-yapisi — tamam (cb66654)
- Ne var: core `structure.py` (`create/update/delete_location`, `create/update/delete_work_item`; hata `duplicate_code`, `invalid_parent`, `in_use`, `invalid_reference`), izin `core.structure.write`; uçlar `POST /projects/{id}/locations|work-items`, `PATCH/DELETE /locations/{id}`, `/work-items/{id}`; `WorkItemOut` artık quantity, weight, cost_code_id, location_id; web `app/structure/ProjectStructure.tsx` (`/structure`, `treeRows`); e2e iş kalemlerini ekrandan girer (e2e.sh psql kalktı)
- Sonraki adımın kullanacağı: `GET /api/v1/projects/{id}/work-items` (aktivite → iş kalemi bağı), `structure.InUse` deseni (RESTRICT → `in_use`)
- Çalıştır: uv run pytest -q tests/db/test_structure_api.py
- Karar: D-123
- Açık/sorun: mevcut kurulumlarda yeni izin için `uv run buildowl seed` yeniden çalıştırılmalı (tekrar çalıştırılabilir)

