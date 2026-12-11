# Faz 6 / 04b — Sipariş ve teslim ekranları

**Oku:** 04a devir notu (talep/teklif ekranları hazır); web `modules/finance` (liste/form kalıbı, `parts.tsx`), D-106, D-107.

**Amaç:** Sipariş listesi, teslim girişi web'de; firma ayrıntısında siparişler; pano bileşeni; uçtan uca e2e.

**Yapılacaklar**
- (04a'da var: talepler, teklif, karşılaştırma, temel sipariş ayrıntısı.) Sipariş listesi
  (menü alt öğesi), doğrudan sipariş formu, taslak siparişte miktar düzeltme, teslim girişi
  (açık miktar), teslimler listesi.
- Ödeme formunda sipariş hedefi etiketi 03b'de eklendi; firma ayrıntısında (supplier) siparişler
  bölümü yuvayla (`supplier.detail`).
- Pano bileşeni: açık siparişler (tutar, gecikmiş teslim).
- vitest + e2e: talep → iki teklif → karşılaştır → sipariş → onay → kısmi teslim → ödeme.

**Bitti sayılır:** tsc + eslint + vitest + e2e yeşil; push.

**Kapsam dışı:** mobil özel ekranlar, PDF şablonu (ayrı karar).
