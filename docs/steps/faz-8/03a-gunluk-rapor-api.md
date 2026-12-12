# Faz 8 / 03a — Günlük şantiye raporu: belge + API

**Oku:** 01–02 devir notları; PROJECT.md bölüm 5 ("DailyReport").

**Amaç:** Şantiye şefinin günlük raporu sunucuda: tarih, hava, ekip ve makine sayıları, yapılan
işler, engeller, o günün fotoğrafları.

**Yapılacaklar**
- Belge türü `site.daily_report` (onaylı rapor değişmez; proje + tarih için tek canlı rapor);
  tablolar rapor, ekip satırları (meslek/taşeron, kişi), makine satırları. Göç.
- Uçlar: oluştur/güncelle/gönder, liste (tarih aralığı, durum), gün görünümü (rapor + o günün
  fotoğrafları), önceki rapor (şablon için).
- Testler: API.

**Bitti sayılır:** API testleri yeşil; push.

**Kapsam dışı:** web ekranları (03b), ilerleme girişi (04), PDF çıktısı.
