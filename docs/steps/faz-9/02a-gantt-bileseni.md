# Faz 9 / 02a — Gantt bileşeni (design)

**Oku:** 01b devir notu; `apps/web/src/design` (Chart bileşeni).

**Amaç:** İş planını gösterecek tasarım sistemi bileşeni (masaüstü öncelikli, telefonda okunur).

**Yapılacaklar**
- design: `Gantt` bileşeni (satır = aktivite, çubuk = planlanan, ince çizgi = temel plan,
  gerçekleşen dolgu; bağımlılık okları; bugün çizgisi; gün/hafta/ay ölçeği; klavye ile gezinme;
  sürükleyerek veya ←/→ ile başlangıç değiştirme isteği `onMove`), vitrine örnek (kurgusal veri).
- Testler: vitest (yardımcılar, çizim, klavye, sürükleme).

**Bitti sayılır:** bileşen vitrinde görünür, testler yeşil; push.

**Kapsam dışı:** modül ekranları (02b), eğriler (03), içe aktarma (04), yazdırma.
