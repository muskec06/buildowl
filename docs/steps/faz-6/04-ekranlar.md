# Faz 6 / 04 — Satınalma ekranları

**Oku:** 03 devir notu; web `modules/finance` (liste/form kalıbı, `parts.tsx`), D-106, D-107.

**Amaç:** Talep, teklif karşılaştırma, sipariş ve teslim web'de; ödeme formunda sipariş hedefi.

**Yapılacaklar**
- Menü "Satınalma": talepler listesi/formu (satır tablosu, gider türü seçici), teklif girişi,
  karşılaştırma tablosu (en düşük vurgulu, "siparişe dönüştür"), sipariş ayrıntısı (belge başlığı,
  teslim girişi, açık miktar), teslimler.
- Ödeme formunda sipariş hedefleri etiketiyle ("Sipariş SPR-…"); firma ayrıntısında (supplier)
  siparişler bölümü yuvayla.
- Pano bileşeni: açık siparişler (tutar, gecikmiş teslim).
- vitest + e2e: talep → iki teklif → karşılaştır → sipariş → onay → kısmi teslim → ödeme.

**Bitti sayılır:** tsc + eslint + vitest + e2e yeşil; push.

**Kapsam dışı:** mobil özel ekranlar, PDF şablonu (ayrı karar).
