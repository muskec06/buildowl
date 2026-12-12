# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-8/05-eksik-is-listesi (pilot kurulum için kullanıcıdan bekleniyor: sunucu/alan adı, SMTP, pilot onay limitleri, uzak yedek hedefi; vitrin onayı D-085)
**Rapor sayacı:** 3/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-12-faz-8-ara.md
**Tamamlanan fazlar:** Faz 0, Faz 1, Faz 2, Faz 3, Faz 4 (2026-12-09), Faz 5 (2026-12-11), Faz 6 (2026-12-11), Faz 7 (2026-12-11)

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
| 8 | Site + mobil | 5 | aktif |
| 9 | Schedule + Contract+ | 5 | bekliyor |
| 10 | Ops+ | 3 | bekliyor |
| 11 | Assistant | 4 | bekliyor |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 8 — Site + mobil

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01a-fotograf-api | steps/faz-8/01a-fotograf-api.md | tamam |
| 01b-fotograf-ekranlari | steps/faz-8/01b-fotograf-ekranlari.md | tamam |
| 02-cevrimdisi-kuyruk | steps/faz-8/02-cevrimdisi-kuyruk.md | tamam |
| 03a-gunluk-rapor-api | steps/faz-8/03a-gunluk-rapor-api.md | tamam |
| 03b-gunluk-rapor-ekranlari | steps/faz-8/03b-gunluk-rapor-ekranlari.md | tamam |
| 04a-ilerleme-api | steps/faz-8/04a-ilerleme-api.md | tamam |
| 04b-ilerleme-ekranlari | steps/faz-8/04b-ilerleme-ekranlari.md | tamam |
| 05-eksik-is-listesi | steps/faz-8/05-eksik-is-listesi.md | bekliyor |

## Devir notları (son 3)

### 04b-ilerleme-ekranlari — tamam (565ef9f)
- Ne var: web `modules/site` (`ProgressFields`: rapor formunda ilerleme satırları, miktar | yüzde, geri gidişte uyarı + gerekçe; `ReportDetail` ilerleme tablosu; `ProgressSummary` `/site/progress`; `widgets.tsx` `SiteProgress`; `progress.ts`: `useProgress`, `percentRatio`, `decimalInput`, `quantityPercent`); menü `site.menu.progress`, pano `site.progress` (tüm roller, order 58)
- Sonraki adımın kullanacağı: satır dizisi deseni (`ProgressFields`), `useProgress(projectId)`; e2e.sh örnek iş kalemleri (E2E.1, E2E.2) psql ile ekler
- Çalıştır: cd apps/web && pnpm vitest run src/modules/site/progress.test.tsx
- Karar: yok (D-121 uygulandı)
- Açık/sorun: iş kalemi yönetim ekranı/API'si yok (Faz 9 iş planı); "önceki" değeri formda yeni satır için projenin son onaylı durumundan (rapor gününden önceyse) gösterilir, sunucu yine denetler

### 04a-ilerleme-api — tamam (f18181c)
- Ne var: calc `progress.py` (`completion`, `physical_progress`, `WeightedItem`); site `ProgressEntry` (göç 0023), `progress.py` (`check_lines`, `approved_states`, `summary`); rapor oluştur/güncellede `progress` satırları; olay `site.progress.recorded` (girişli rapor onayında)
- Sonraki adımın kullanacağı: `progress: [{work_item_id, quantity | percent, reason}]` (POST/PATCH `/site/reports`; PATCH listeyi değiştirir), ayrıntıda `progress[]` (`completion`, `previous_percent`, `backwards`), `GET /api/v1/site/progress?project_id=&as_of=` → `physical_percent`, `reported_at`, `items[]`
- Çalıştır: uv run pytest -q buildowl/modules/site/tests/test_progress.py tests/calc/test_progress.py
- Karar: D-121
- Açık/sorun: hatalar `progress_backwards`, `progress_no_plan`, `progress_parent_item` (i18n eklendi); iş kalemi yönetim ekranı yok (iş kalemleri içe aktarma/tohumdan)

### 03b-gunluk-rapor-ekranlari — tamam (44da695)
- Ne var: web `modules/site` (`ReportList`, `ReportForm`: `NewReport`/`ReportEdit`, ekip/makine satırları, "Önceki günden kopyala", kayıt `offlineQueue.send` ile; `ReportDetail`: belge başlığı, ekip/makine tabloları, günün fotoğrafları + `PhotoDialog`; `reports.ts`: `useReport`, `wholeNumber`, `WEATHER`); menü `site.menu.reports` `/site/reports`; e2e `site-reports.e2e.mjs` (telefon: rapor → onay → fotoğraflı gün)
- Sonraki adımın kullanacağı: rapor formu deseni (satır dizileri `useForm` + `offlineQueue.send` JSON), `useReport`, `/site/reports/{id}` ayrıntısı (04 ilerleme girişi rapora bağlanabilir)
- Çalıştır: cd apps/web && pnpm vitest run src/modules/site/reports.test.tsx
- Karar: yok (D-119, D-120 uygulandı)
- Açık/sorun: çevrimdışı oluşturulan rapor kuyruğa girince ayrıntıya değil listeye dönülür; e2e dosyaları ortak veritabanını paylaşır (site.e2e kendi etiketiyle sayar)

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
