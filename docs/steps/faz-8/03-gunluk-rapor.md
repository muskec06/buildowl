# Faz 8 / 03 — Günlük şantiye raporu

**Oku:** 01–02 devir notları; PROJECT.md bölüm 5 ("DailyReport").

**Amaç:** Şantiye şefinin günlük raporu: tarih, hava, ekip ve makine sayıları, yapılan işler,
engeller, o günün fotoğrafları.

**Yapılacaklar**
- Belge türü `site.daily_report` (onaylı rapor değişmez; proje + tarih tekil); tablolar rapor,
  ekip satırları (meslek/taşeron, kişi), makine satırları. Göç.
- Uçlar: oluştur/güncelle/gönder, liste (tarih aralığı), gün görünümü (rapor + fotoğraflar).
- Web: mobil öncelikli form (çevrimdışı kuyruk ile), liste, ayrıntı; şablon: önceki günden kopyala.
- Testler: API + vitest.

**Bitti sayılır:** rapor telefondan girilir, onaylanır, fotoğraflarıyla görüntülenir; push.

**Kapsam dışı:** ilerleme girişi (04), PDF çıktısı.
