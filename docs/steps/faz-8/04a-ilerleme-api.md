# Faz 8 / 04a — İlerleme API

**Oku:** 03a/03b devir notları; PROJECT.md bölüm 5 ("ProgressEntry", `WorkItem`), bölüm 6 ("İlerleme").

**Amaç:** İş kalemi bazında miktar veya yüzde ilerleme girişi (günlük rapora bağlı) ve
projenin fiziksel ilerlemesi.

**Yapılacaklar**
- calc `progress.py`: tamamlanma % (miktar/plan miktarı veya yüzde), fiziksel ilerleme =
  Σ (ağırlık × tamamlanma %); altın testlere dokunmaz.
- Tablo `site_progress_entry` (günlük rapora bağlı, iş kalemi, miktar | yüzde); kümülatif
  geri gidemez (uyarı + gerekçe).
- Uçlar: giriş (rapor oluştur/güncelle içinde `progress`), iş kalemi bazında son durum ve
  proje fiziksel ilerlemesi (`GET /site/progress`); olay `site.progress.recorded` (rapor onayında).
- Testler: calc + API.

**Bitti sayılır:** ilerleme girişi raporla onaylanır, proje ilerleme yüzdesi uçtan okunur; push.

**Kapsam dışı:** ekranlar ve pano bileşeni (04b); planlanan eğri (Faz 9 iş planı).
