# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-9/02b-gantt-ekrani (pilot kurulum için kullanıcıdan bekleniyor: sunucu/alan adı, SMTP, pilot onay limitleri, uzak yedek hedefi; vitrin onayı D-085)
**Rapor sayacı:** 3/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-12-faz-8-faz-sonu.md
**Tamamlanan fazlar:** Faz 0, Faz 1, Faz 2, Faz 3, Faz 4 (2026-12-09), Faz 5 (2026-12-11), Faz 6 (2026-12-11), Faz 7 (2026-12-11), Faz 8 (2026-12-12)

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
| 7 | Cost | 5 | tamam |
| 8 | Site + mobil | 5 | tamam |
| 9 | Schedule + Contract+ | 5 | aktif |
| 10 | Ops+ | 3 | bekliyor |
| 11 | Assistant | 4 | bekliyor |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 9 — Schedule + Contract+

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01a-proje-yapisi | steps/faz-9/01a-proje-yapisi.md | tamam |
| 01b-aktiviteler | steps/faz-9/01b-aktiviteler.md | tamam |
| 02a-gantt-bileseni | steps/faz-9/02a-gantt-bileseni.md | tamam |
| 02b-gantt-ekrani | steps/faz-9/02b-gantt-ekrani.md | bekliyor |
| 03-planlanan-gerceklesen | steps/faz-9/03-planlanan-gerceklesen.md | bekliyor |
| 04-is-plani-ice-aktarma | steps/faz-9/04-is-plani-ice-aktarma.md | bekliyor |
| 05-ek-is-teminat-iadesi-kesin-hesap | steps/faz-9/05-ek-is-teminat-iadesi-kesin-hesap.md | bekliyor |

## Devir notları (son 3)

### 02a-gantt-bileseni — tamam (7ffc689)
- Ne var: design `components/Gantt.tsx` (`Gantt`: planlanan çubuk, temel plan çizgisi, gerçekleşen dolgu, kritik = danger tonu, kilometre taşı elmas, FS/SS/FF okları, bugün çizgisi, gün/hafta/ay ölçeği, hafta sonu gölgesi; satırlar dolaşan odak ↑/↓/Home/End, Enter `onOpen`, ←/→ ve sürükleme `onMove(id, yeniBaşlangıç)`), yardımcılar `dayNumber`, `addDays`, `ganttRange`, `ganttTicks`; vitrinde "Gantt" örneği (kurgusal)
- Sonraki adımın kullanacağı: `<Gantt label rows links scale onScaleChange today selectedId onSelect onOpen onMove />`, `GanttRow` (start/finish, baseline*, actual*, critical, milestone, level)
- Çalıştır: cd apps/web && pnpm vitest run src/design/components/Gantt.test.tsx
- Karar: 02 adımı 02a (bileşen) / 02b (ekran) bölündü; Gantt ECharts değil SVG (klavye, sürükleme, ok çizimi)
- Açık/sorun: tarih ekseni takvim günü (tatiller gölgelenmez, yalnız hafta sonu)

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

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
