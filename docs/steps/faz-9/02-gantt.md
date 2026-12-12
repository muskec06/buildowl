# Faz 9 / 02 — Gantt ekranı

**Oku:** 01 devir notu; `apps/web/src/design` (Chart bileşeni), DESIGN kuralları.

**Amaç:** İş planını Gantt üzerinde görmek ve düzenlemek (masaüstü öncelikli, telefonda okunur).

**Yapılacaklar**
- design: `Gantt` bileşeni (satır = aktivite, çubuk = planlanan, ince çizgi = temel plan,
  gerçekleşen dolgu; bağımlılık okları; bugün çizgisi; gün/hafta/ay ölçeği; klavye ile gezinme),
  vitrine örnek (kurgusal veri).
- Web `modules/schedule`: aktivite listesi + Gantt, aktivite formu (bağımlılıklar), sürükleyerek
  tarih değiştirme (kaydetmeden önce onay), kritik yol vurgusu; menü `schedule.menu`.
- Testler: vitest; e2e (aktivite ekle → bağımlılık → Gantt'ta görünür).

**Bitti sayılır:** Gantt'ta plan görülür ve düzenlenir; e2e yeşil; push.

**Kapsam dışı:** eğriler (03), içe aktarma (04), yazdırma.
