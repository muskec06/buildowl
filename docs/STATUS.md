# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-9/04b-is-plani-ice-aktarma-ekrani (pilot kurulum için kullanıcıdan bekleniyor: sunucu/alan adı, SMTP, pilot onay limitleri, uzak yedek hedefi; vitrin onayı D-085)
**Rapor sayacı:** 2/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-12-faz-9-ara.md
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
| 02b-gantt-ekrani | steps/faz-9/02b-gantt-ekrani.md | tamam |
| 03-planlanan-gerceklesen | steps/faz-9/03-planlanan-gerceklesen.md | tamam |
| 04a-is-plani-ice-aktarma-api | steps/faz-9/04a-is-plani-ice-aktarma-api.md | tamam |
| 04b-is-plani-ice-aktarma-ekrani | steps/faz-9/04b-is-plani-ice-aktarma-ekrani.md | bekliyor |
| 05-ek-is-teminat-iadesi-kesin-hesap | steps/faz-9/05-ek-is-teminat-iadesi-kesin-hesap.md | bekliyor |

## Devir notları (son 3)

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

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
