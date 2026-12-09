# Faz 3 / 04 — Sözleşme ekranları

**Oku:** 03 devir notu; faz-2/01 devir notu (uçlar); D-076.

**Amaç:** Sözleşme listesi, ayrıntı (özet + hakedişler + bağlam paneli), oluştur/düzenle/gönder.

**Yapılacaklar**
- Liste: proje, taraf, birim, durum süzgeci; tutar sütunları maskeli kullanıcıda gizli.
- Ayrıntı: sözleşme özeti (calc alanları), uyarı rozetleri, hakediş tablosu, belge başlığı.
- Form: oluştur, taslağı düzenle, düzeltme (gerekçe + değişiklikler, `/R<n>` önerisi).
- Taraf ve birim seçiciler (çekirdek listeleri; gerekiyorsa küçük salt okunur uç).

**Bitti sayılır:** Playwright: oluştur → düzenle → gönder → (başka kullanıcı) onayla; tsc +
vitest temiz; push.

**Kapsam dışı:** Hakediş formu (05), pano (06).
