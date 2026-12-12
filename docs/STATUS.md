# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-8/04-ilerleme-girisi (pilot kurulum için kullanıcıdan bekleniyor: sunucu/alan adı, SMTP, pilot onay limitleri, uzak yedek hedefi; vitrin onayı D-085)
**Rapor sayacı:** 1/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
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
| 04-ilerleme-girisi | steps/faz-8/04-ilerleme-girisi.md | bekliyor |
| 05-eksik-is-listesi | steps/faz-8/05-eksik-is-listesi.md | bekliyor |

## Devir notları (son 3)

### 03b-gunluk-rapor-ekranlari — tamam (44da695)
- Ne var: web `modules/site` (`ReportList`, `ReportForm`: `NewReport`/`ReportEdit`, ekip/makine satırları, "Önceki günden kopyala", kayıt `offlineQueue.send` ile; `ReportDetail`: belge başlığı, ekip/makine tabloları, günün fotoğrafları + `PhotoDialog`; `reports.ts`: `useReport`, `wholeNumber`, `WEATHER`); menü `site.menu.reports` `/site/reports`; e2e `site-reports.e2e.mjs` (telefon: rapor → onay → fotoğraflı gün)
- Sonraki adımın kullanacağı: rapor formu deseni (satır dizileri `useForm` + `offlineQueue.send` JSON), `useReport`, `/site/reports/{id}` ayrıntısı (04 ilerleme girişi rapora bağlanabilir)
- Çalıştır: cd apps/web && pnpm vitest run src/modules/site/reports.test.tsx
- Karar: yok (D-119, D-120 uygulandı)
- Açık/sorun: çevrimdışı oluşturulan rapor kuyruğa girince ayrıntıya değil listeye dönülür; e2e dosyaları ortak veritabanını paylaşır (site.e2e kendi etiketiyle sayar)

### 03a-gunluk-rapor-api — tamam (86f5f00)
- Ne var: site `DailyReport`, `DailyCrew`, `DailyEquipment` (göç 0022); belge `site.daily_report` (GNR); service `create_report`, `update_report`, `submit_report`, `get_report`, `list_reports`, `previous_report`, `report_photos`; hata `report_exists`, `temp_order`; ara rapor docs/reports/2026-12-12-faz-8-ara.md
- Sonraki adımın kullanacağı: `POST/GET /api/v1/site/reports` (liste: project_id, date_from, date_to, status), `GET/PATCH /site/reports/{id}` (`DailyReportDetailOut`: report, document, crew, equipment, photos), `POST /site/reports/{id}/submit`, `GET /site/reports/previous?project_id=&before=` (şablon; yoksa null)
- Çalıştır: uv run pytest -q buildowl/modules/site/tests/test_daily_report.py
- Karar: D-120
- Açık/sorun: tek canlı rapor kuralı DB kısıtı değil, servis kontrolü; menü 03b'de

### 02-cevrimdisi-kuyruk — tamam (86b50a4)
- Ne var: web `app/offline` (`queue.ts`: `OfflineQueue` `send`/`enqueue`/`flush`/`retry`/`discard`, `offlineQueue`; `store.ts`: `IdbStore`, `MemoryStore`; `hooks.ts`: `useOfflineQueue`, `useQueueEntries`, `useQueueEvents`, `useOnline`; `QueueIndicator` başlıkta); fotoğraf yükleme kuyruktan (`uploadPhoto` → `done|duplicate|queued`); `public/sw.js` v3 (giriş varlıkları + referans GET önbelleği, çıkışta `clear-api`); e2e çevrimdışı senaryo (yeniden yükleme dahil)
- Sonraki adımın kullanacağı: `offlineQueue.send({method, path, body: {kind: "json"|"form"}, key, label, invalidate})` → `{state: "sent", status, data} | {state: "queued", id}`; `useQueueEvents` (sonradan gönderileni yakalamak için)
- Çalıştır: cd apps/web && pnpm vitest run src/app/offline
- Karar: D-119
- Açık/sorun: çevrimdışı açılış yalnız daha önce ziyaret edilmiş ekranlarda (tembel parçalar ziyaretle önbelleğe girer); jsdom'da FormData dosya adı sınanamıyor (e2e sınıyor)

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
