# Faz 20 / 01 — Nakit akışı satırları ve teklif düzenleme

**Amaç:** Nakit akışında sipariş ve gider ödemeleri ayrı görünsün; girilen teklif silinip yeniden yazılmadan düzeltilsin.

**Yapılacaklar**
- Nakit akışı: hakediş, avans, teminat, sipariş ve gider ayrı satır; toplamlar `buildowl/calc`'ten.
- Teklif düzenleme: siparişe dönüşmemiş teklifte fiyat, KDV, vade ve not değişir; denetim kaydına gider.

**Bitti sayılır:** satırların toplamı eski toplamla aynı; siparişe dönüşmüş teklif değişmez; testler yeşil.

**Kapsam dışı:** banka hareketi eşleştirme.
