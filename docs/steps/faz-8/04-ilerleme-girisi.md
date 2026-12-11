# Faz 8 / 04 — İlerleme girişi

**Oku:** 03 devir notu; PROJECT.md bölüm 5 ("ProgressEntry", `WorkItem`), bölüm 6 ("İlerleme").

**Amaç:** İş kalemi bazında miktar veya yüzde ilerleme girişi ve fiziksel ilerleme.

**Yapılacaklar**
- calc `progress.py`: tamamlanma % (miktar/plan miktarı veya yüzde), fiziksel ilerleme =
  Σ (ağırlık × tamamlanma %); altın testlere dokunmaz.
- Tablo `site_progress_entry` (günlük rapora bağlı, iş kalemi, miktar | yüzde); kümülatif
  geri gidemez (uyarı + gerekçe).
- Uçlar: giriş, iş kalemi bazında son durum, proje fiziksel ilerlemesi; olay `site.progress.recorded`.
- Web: rapor içinde ilerleme tablosu, proje ilerleme özeti; pano bileşeni `site.progress`.
- Testler: calc + API + vitest.

**Bitti sayılır:** ilerleme girişi raporla onaylanır, proje ilerleme yüzdesi panoda; push.

**Kapsam dışı:** planlanan eğri (Faz 9 iş planı).
