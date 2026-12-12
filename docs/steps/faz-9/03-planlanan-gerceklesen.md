# Faz 9 / 03 — Planlanan–gerçekleşen eğrisi

**Oku:** 01–02 devir notları; Faz 8 04a devir notu (`GET /site/progress`, `site.progress.recorded`);
PROJECT.md bölüm 6 ("İlerleme").

**Amaç:** Projenin planlanan ve gerçekleşen fiziksel ilerleme (S) eğrisi ve sapma uyarısı.

**Yapılacaklar**
- calc: aktivite ağırlığı × zaman içinde doğrusal dağılım → planlanan kümülatif % (gün/hafta/ay);
  gerçekleşen eğri onaylı ilerleme girişlerinden (site sağlayıcısı ile, modül sınırı korunur:
  `Provider("schedule.actual_progress", ...)`).
- Uç: `GET /schedule/curve?project_id=&basis=week` (planlanan, temel plan, gerçekleşen, sapma).
- Web: eğri grafiği (Chart), pano bileşeni `schedule.curve`, gecikme uyarısı (uyarı kuralları).
- Testler: calc (elle hesaplanan eğri) + API + vitest.

**Bitti sayılır:** panoda planlanan–gerçekleşen eğrisi; push.

**Kapsam dışı:** maliyet eğrisi (kazanılmış değer), kaynak histogramı.
