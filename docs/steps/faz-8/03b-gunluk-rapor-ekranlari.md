# Faz 8 / 03b — Günlük şantiye raporu: ekranlar

**Oku:** 03a devir notu; `apps/web/src/modules/site`, `app/offline` (D-119), cost ekran deseni.

**Amaç:** Raporu telefondan girmek, onaya göndermek, fotoğraflarıyla görmek.

**Yapılacaklar**
- Web: mobil öncelikli form (oluştur/güncelle çevrimdışı kuyrukla), liste, ayrıntı (belge başlığı,
  ekip/makine, o günün fotoğrafları); şablon: önceki günden kopyala. Menü `site.menu.reports`.
- Testler: vitest; e2e (telefonda rapor → onay → fotoğraflarıyla görünüm).

**Bitti sayılır:** rapor telefondan girilir, onaylanır, fotoğraflarıyla görüntülenir; push.

**Kapsam dışı:** ilerleme girişi (04), PDF çıktısı.
