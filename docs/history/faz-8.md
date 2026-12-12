

### 03b-gunluk-rapor-ekranlari — tamam (44da695)
- Ne var: web `modules/site` (`ReportList`, `ReportForm`: `NewReport`/`ReportEdit`, ekip/makine satırları, "Önceki günden kopyala", kayıt `offlineQueue.send` ile; `ReportDetail`: belge başlığı, ekip/makine tabloları, günün fotoğrafları + `PhotoDialog`; `reports.ts`: `useReport`, `wholeNumber`, `WEATHER`); menü `site.menu.reports` `/site/reports`; e2e `site-reports.e2e.mjs` (telefon: rapor → onay → fotoğraflı gün)
- Sonraki adımın kullanacağı: rapor formu deseni (satır dizileri `useForm` + `offlineQueue.send` JSON), `useReport`, `/site/reports/{id}` ayrıntısı (04 ilerleme girişi rapora bağlanabilir)
- Çalıştır: cd apps/web && pnpm vitest run src/modules/site/reports.test.tsx
- Karar: yok (D-119, D-120 uygulandı)
- Açık/sorun: çevrimdışı oluşturulan rapor kuyruğa girince ayrıntıya değil listeye dönülür; e2e dosyaları ortak veritabanını paylaşır (site.e2e kendi etiketiyle sayar)
