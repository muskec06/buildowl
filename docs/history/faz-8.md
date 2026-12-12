

### 03b-gunluk-rapor-ekranlari — tamam (44da695)
- Ne var: web `modules/site` (`ReportList`, `ReportForm`: `NewReport`/`ReportEdit`, ekip/makine satırları, "Önceki günden kopyala", kayıt `offlineQueue.send` ile; `ReportDetail`: belge başlığı, ekip/makine tabloları, günün fotoğrafları + `PhotoDialog`; `reports.ts`: `useReport`, `wholeNumber`, `WEATHER`); menü `site.menu.reports` `/site/reports`; e2e `site-reports.e2e.mjs` (telefon: rapor → onay → fotoğraflı gün)
- Sonraki adımın kullanacağı: rapor formu deseni (satır dizileri `useForm` + `offlineQueue.send` JSON), `useReport`, `/site/reports/{id}` ayrıntısı (04 ilerleme girişi rapora bağlanabilir)
- Çalıştır: cd apps/web && pnpm vitest run src/modules/site/reports.test.tsx
- Karar: yok (D-119, D-120 uygulandı)
- Açık/sorun: çevrimdışı oluşturulan rapor kuyruğa girince ayrıntıya değil listeye dönülür; e2e dosyaları ortak veritabanını paylaşır (site.e2e kendi etiketiyle sayar)

### 04a-ilerleme-api — tamam (f18181c)
- Ne var: calc `progress.py` (`completion`, `physical_progress`, `WeightedItem`); site `ProgressEntry` (göç 0023), `progress.py` (`check_lines`, `approved_states`, `summary`); rapor oluştur/güncellede `progress` satırları; olay `site.progress.recorded` (girişli rapor onayında)
- Sonraki adımın kullanacağı: `progress: [{work_item_id, quantity | percent, reason}]` (POST/PATCH `/site/reports`; PATCH listeyi değiştirir), ayrıntıda `progress[]` (`completion`, `previous_percent`, `backwards`), `GET /api/v1/site/progress?project_id=&as_of=` → `physical_percent`, `reported_at`, `items[]`
- Çalıştır: uv run pytest -q buildowl/modules/site/tests/test_progress.py tests/calc/test_progress.py
- Karar: D-121
- Açık/sorun: hatalar `progress_backwards`, `progress_no_plan`, `progress_parent_item` (i18n eklendi); iş kalemi yönetim ekranı yok (iş kalemleri içe aktarma/tohumdan)

### 04b-ilerleme-ekranlari — tamam (565ef9f)
- Ne var: web `modules/site` (`ProgressFields`: rapor formunda ilerleme satırları, miktar | yüzde, geri gidişte uyarı + gerekçe; `ReportDetail` ilerleme tablosu; `ProgressSummary` `/site/progress`; `widgets.tsx` `SiteProgress`; `progress.ts`: `useProgress`, `percentRatio`, `decimalInput`, `quantityPercent`); menü `site.menu.progress`, pano `site.progress` (tüm roller, order 58)
- Sonraki adımın kullanacağı: satır dizisi deseni (`ProgressFields`), `useProgress(projectId)`; e2e.sh örnek iş kalemleri (E2E.1, E2E.2) psql ile ekler
- Çalıştır: cd apps/web && pnpm vitest run src/modules/site/progress.test.tsx
- Karar: yok (D-121 uygulandı)
- Açık/sorun: iş kalemi yönetim ekranı/API'si yok (Faz 9 iş planı); "önceki" değeri formda yeni satır için projenin son onaylı durumundan (rapor gününden önceyse) gösterilir, sunucu yine denetler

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
| 05a-eksik-is-api | steps/faz-8/05a-eksik-is-api.md | tamam |
| 05b-eksik-is-ekranlari-kapanis | steps/faz-8/05b-eksik-is-ekranlari-kapanis.md | tamam |
