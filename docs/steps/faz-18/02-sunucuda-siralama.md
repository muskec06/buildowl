# Faz 18 / 02 — Uzun listelerde arama ve sıralama sunucuda

**Amaç:** Arama veya sıralama bütün sayfaları indiriyordu; büyük projede yavaştı ve belge durumu, tarih gibi
ekranda görünen metin aranamıyordu.

**Yapılacaklar**
- Çekirdekte `ListView` + `list_page`: arama, sıralama, sayfalama; tutar izni olmayan tutarla arayamaz, sıralayamaz.
- Sözleşme, hakediş, ödeme, çek, talep, sipariş, gider listeleri ve Excel çıktıları bunu kullanır.
- Web: `useServerView`, `DataTable remote`.

**Bitti sayılır:** sıra gösterilen tutarlarla aynı (test); sayfalar birleşince eksik/tekrar yok; `volume.py` sınırları içinde.

**Kapsam dışı:** kısa listeler (firma, bütçe, günlük rapor, eksik iş) tarayıcıda sıralanır.
