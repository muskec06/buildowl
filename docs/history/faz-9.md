# Faz 9 — devir notu arşivi

### 05b-kapanis-ekranlari-faz-sonu — tamam (4924edb)
- Ne var: web `modules/contract/closeout.tsx` (`CloseoutSection`, `CloseoutDialog`, `FinalAccountFigures`, `useCloseout`, `useRefreshCloseout`), `CloseoutRecord.tsx` (`/contract/closeout/:entityId`, belge başlığı + gönder); `GET /contract/closeout-records/{entity_id}`; web_path üç türde; e2e `contract-closeout.e2e.mjs`; Faz 9 raporu, Faz 10 adım dosyaları
- Sonraki adımın kullanacağı: `core/auth/provider.py` (`AuthProvider`), giriş ekranı; e2e kullanıcıları scripts/e2e.sh
- Çalıştır: bash scripts/e2e.sh
- Karar: yok (D-127 uygulandı); canlı kesin hesapta "Hakediş ekle" gizlenir
- Açık/sorun: kesin hesap onay beklerken gelen ödeme rakama girmez (gönderimde hesaplanır)

### 05a-ek-is-teminat-kesin-hesap-api — tamam (52040a9)
- Ne var: calc/closeout.py (`final_account`, `releasable`, `total_extra_work`); contract/closeout.py (EKI/TIA/KHS oluştur/gönder, `get_closeout`, vetolar); göç 0026; `PaymentKind.RETENTION` + finance `on_release_cancelled`
- Sonraki adımın kullanacağı: `GET /contract/contracts/{id}/closeout` (CloseoutOut), POST `.../extra-works|retention-releases|final-account`, `/extra-works|retention-releases|final-accounts/{id}/submit`
- Çalıştır: uv run pytest -q tests/integration/test_contract_closeout.py
- Karar: D-127 (kapanış belgeleri, "kapandı" türetilir); rapor sayacı 4/4 — rapor 05b faz sonu raporuyla birleşir
- Açık/sorun: yeni belge türlerinde web_path yok (05b sözleşme sayfasına bağlar); hata kodları `contract_closed|not_approved|open_items|release_exceeds` i18n'i 05b'de

### 04b-is-plani-ice-aktarma-ekrani — tamam (f9749f0)
- Ne var: web `modules/schedule/ImportScreen.tsx` (`/schedule/import`: XML seç → önizleme (sayılar, tür/kod/ad/işlem/hata tablosu, döngü uyarısı) → Uygula → `/schedule`); iş programında "İçe aktar" düğmesi; `schedule_import_*` hata metinleri; e2e örnek XML aktarımı
- Sonraki adımın kullanacağı: yok (05 contract modülünde)
- Çalıştır: cd apps/web && pnpm vitest run src/modules/schedule ; bash scripts/e2e.sh
- Karar: yok (D-126 uygulandı)
- Açık/sorun: içe aktarma ekranı `schedule.write` + `core.structure.write` ister (editor, admin)

### 04a-is-plani-ice-aktarma-api — tamam (009ab12)
- Ne var: schedule `msproject.py` (`parse` → `XmlPlan`: görevler WBS kodlu, özet → üst kalem, süre/gecikme iş gününe, temel plan 0, FS/SS/FF; SF ve kodsuz görev hata satırı; defusedxml), `importer.py` (`import_xml`: kod üzerinden ekle/güncelle, öncülsüz görevde başlangıç = en erken başlangıç, dosyadaki ardıllar için bağlar eşitlenir, döngü tümden reddedilir); `POST /schedule/import?project_id=&dry_run=` (multipart `file`, `ImportResult`: rows[kind, code, name, action, error], counts, cycle); CLI `buildowl import-mpp-xml <xml> [--project P001] [--dry-run]`; örnek `tests/fixtures/ornek_is_plani.xml`
- Sonraki adımın kullanacağı: `POST /api/v1/schedule/import` (önizleme varsayılan), hata kodları `schedule_import_*`
- Çalıştır: uv run pytest -q buildowl/modules/schedule/tests/test_import.py
- Karar: D-126; 04 adımı 04a (arka uç) / 04b (ekran) bölündü; yeni bağımlılık defusedxml
- Açık/sorun: hata satırları atlanır (kısmi aktarım); dosyada artık olmayan aktiviteler silinmez

### 03-planlanan-gerceklesen — tamam (0cd6e0f)
- Ne var: calc `curve.py` (`period_ends` gün/hafta/ay, `planned_curve`: ağırlık × iş günü doğrusal dağılım); site sağlayıcısı `schedule.actual_progress` (`progress.progress_series`, onaylı girişlerden tarih başına fiziksel %); schedule `curve.py` (`project_curve`, eşik parametresi `schedule.delay_threshold`, varsayılan 5 puan); `GET /schedule/curve?project_id=&basis=`; design `Chart` artık `kind="line"`, `max`, `reference` (kesikli temel plan); web `curve.tsx` (`CurveView`, `CurveBlock`), `/schedule`'da eğri kartı, pano `schedule.curve` (tam genişlik)
- Sonraki adımın kullanacağı: aktiviteler `POST /schedule/activities` + `/dependencies` (içe aktarma bunları veya servis fonksiyonlarını kullanır)
- Çalıştır: uv run pytest -q tests/calc/test_curve.py buildowl/modules/schedule ; cd apps/web && pnpm vitest run src/modules/schedule
- Karar: D-125
- Açık/sorun: gerçekleşen eğri dönem sonlarında çizilir (bugünkü değer kartta); hiç ilerleme girilmemiş projede "plan gerisinde" görünür

### 02b-gantt-ekrani — tamam (d5ebe0c)
- Ne var: web `modules/schedule` (`PlanScreen`: Gantt + aktivite tablosu, sürükle/←→ → onay → `not_before`, temel planı kaydet (üzerine yazmada onay), silme onayı; `ActivityDialog` + öncüller (FS/SS/FF, gecikme); `CalendarDialog` (`parseHolidays`); `schedule.ts` `usePlan`, `ganttRows`, `ganttLinks`); menü `schedule.menu` (/schedule, order 36); e2e `schedule.e2e.mjs`; ara rapor docs/reports/2026-12-12-faz-9-ara.md
- Sonraki adımın kullanacağı: `usePlan(projectId)` (activities: planned/baseline/actual, weight, work_item_id), `GET /schedule/plan`
- Çalıştır: cd apps/web && pnpm vitest run src/modules/schedule ; bash scripts/e2e.sh
- Karar: yok (D-124 uygulandı)
- Açık/sorun: öncüller yalnız kayıtlı aktivitede düzenlenir; Gantt tatilleri gölgelemez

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

## Faz 9 — Schedule + Contract+

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01a-proje-yapisi | steps/faz-9/01a-proje-yapisi.md | tamam |
| 01b-aktiviteler | steps/faz-9/01b-aktiviteler.md | tamam |
| 02a-gantt-bileseni | steps/faz-9/02a-gantt-bileseni.md | tamam |
| 02b-gantt-ekrani | steps/faz-9/02b-gantt-ekrani.md | tamam |
| 03-planlanan-gerceklesen | steps/faz-9/03-planlanan-gerceklesen.md | tamam |
| 04a-is-plani-ice-aktarma-api | steps/faz-9/04a-is-plani-ice-aktarma-api.md | tamam |
| 04b-is-plani-ice-aktarma-ekrani | steps/faz-9/04b-is-plani-ice-aktarma-ekrani.md | tamam |
| 05a-ek-is-teminat-kesin-hesap-api | steps/faz-9/05a-ek-is-teminat-kesin-hesap-api.md | tamam |
| 05b-kapanis-ekranlari-faz-sonu | steps/faz-9/05b-kapanis-ekranlari-faz-sonu.md | tamam |
