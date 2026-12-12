# Faz 9 / 02b — İş programı ekranı

**Oku:** 02a ve 01b devir notları; `design/components/Gantt.tsx`.

**Amaç:** İş planını Gantt üzerinde görmek ve düzenlemek.

**Yapılacaklar**
- Web `modules/schedule`: aktivite listesi + Gantt (`GET /schedule/plan`), takvim ayarı
  (başlangıç, cumartesi, tatiller), aktivite formu (iş kalemi, süre, ağırlık, kısıt,
  gerçekleşen tarihler, bağımlılıklar), sürükleyerek tarih değiştirme (`onMove` → onay
  penceresi → `not_before`), kritik yol vurgusu, "temel planı kaydet"; menü `schedule.menu`.
- Testler: vitest; e2e (aktivite ekle → bağımlılık → Gantt'ta görünür).

**Bitti sayılır:** Gantt'ta plan görülür ve düzenlenir; e2e yeşil; push.

**Kapsam dışı:** eğriler (03), içe aktarma (04), yazdırma.
