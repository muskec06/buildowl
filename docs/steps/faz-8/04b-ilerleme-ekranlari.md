# Faz 8 / 04b — İlerleme ekranları

**Oku:** 04a devir notu; 03b devir notu (rapor formu deseni).

**Amaç:** Günlük rapor içinde ilerleme girişi, proje ilerleme özeti ve pano bileşeni.

**Yapılacaklar**
- Web: rapor formunda ilerleme tablosu (iş kalemi seçimi, miktar | yüzde, geri gidişte
  gerekçe alanı ve uyarı), rapor ayrıntısında ilerleme tablosu; proje ilerleme özeti ekranı
  (`GET /site/progress`: iş kalemi bazında son durum, fiziksel %).
- Pano bileşeni `site.progress` (manifest `widgets`; proje fiziksel ilerleme %).
- Testler: vitest; e2e (telefonda ilerleme girişi → onay → panoda yüzde).

**Bitti sayılır:** ilerleme girişi raporla onaylanır, proje ilerleme yüzdesi panoda; push.

**Kapsam dışı:** planlanan eğri (Faz 9 iş planı); iş kalemi yönetim ekranları.
