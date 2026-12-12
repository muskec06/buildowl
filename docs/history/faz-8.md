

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

### 05a-eksik-is-api — tamam (b3c821e)
- Ne var: site `PunchItem`, `PunchEvent`, `PunchPhoto` (göç 0024); `punch.py` (`create_item`, `update_item`, `transition`, `add_photos`, `list_items`, `get_item`, `TRANSITIONS`); izinler `site.punch.write`, `site.punch.close`; hata `punch_transition`, `punch_note_required`, `punch_closed`, `photo_linked`; ara rapor docs/reports/2026-12-12-faz-8-ara-2.md
- Sonraki adımın kullanacağı: `GET/POST /api/v1/site/punch` (süzgeç: project_id, status, party_id, location_id, overdue), `GET/PATCH /site/punch/{id}` (`PunchDetailOut`: item (code, overdue, can_edit, transitions), photos[{stage, photo}], events), `POST /site/punch/{id}/transition` {to, note, photo_ids}, `POST /site/punch/{id}/photos`
- Çalıştır: uv run pytest -q buildowl/modules/site/tests/test_punch.py
- Karar: D-122
- Açık/sorun: menü ve ekranlar 05b'de; eksik iş olayı yayımlanmıyor (bildirim Faz 12)

### 05b-eksik-is-ekranlari-kapanis — tamam (9a958ca)
- Ne var: web `modules/site` (`PunchList` süzgeçli liste, `PunchForm`: `NewPunch` (`?photo=` ile fotoğraftan, kamera ile ek fotoğraf; kayıt `offlineQueue.send`), `PunchEdit`, `PunchDetail`: fotoğraflar (aşama), geçiş düğmeleri + not + düzeltme fotoğrafı, geçmiş; `punch.ts`); `PhotoDialog`'da "Eksik iş aç"; menü `site.menu.punch`; e2e site.e2e eksik iş aç → giderildi → kapat; Faz 8 raporu, Faz 9 adım dosyaları
- Sonraki adımın kullanacağı: Faz 9/01 `WorkItem` yazma uçları (şimdi yalnız `GET /projects/{id}/work-items`); `useWorkItems`, `useLocations` (site/parts.ts)
- Çalıştır: cd apps/web && pnpm vitest run src/modules/site/punch.test.tsx ; bash scripts/e2e.sh
- Karar: yok (D-122 uygulandı)
- Açık/sorun: çevrimdışı çekilen fotoğraf eksik işe sonradan eklenir (kuyruktaki fotoğrafın kimliği yok); site.e2e küçük resim kontrolü beklemeli yapıldı (zamanlama)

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
