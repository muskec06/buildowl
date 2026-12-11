# Faz 6 / 03 — Sipariş ve teslim

**Oku:** 02 devir notu; PROJECT.md bölüm 6 maliyet formülü (taahhüt/gerçekleşen; grep); D-103.

**Amaç:** Tekliften sipariş, kısmi teslim; ödemenin siparişe dağıtılması.

**Yapılacaklar**
- Belge türü `procurement.order` (SPR, onay akışı): teklif seçilerek (satırlar ve fiyatlar
  kopyalanır) veya doğrudan; satır miktarı ≤ talep (uyarı). Delivery (teslim, kayıt): tarih,
  irsaliye no, satır başına teslim miktarı; teslim > sipariş ret; açık miktar calc'ta.
- Finance dağıtımı: hedef türü `purchase_order` açılır — procurement sağlayıcısı
  `finance.payment_targets` / `finance.open_targets` sipariş borcunu (onaylı sipariş KDV dahil
  toplamı) verir; canlı ödemesi olan sipariş iptal edilemez (finance vetosu, D-103 kalıbı).
- Olaylar `procurement.order.approved|cancelled`, `procurement.delivery.recorded` (Faz 7 cost dinler).
- Testler: kısmi teslim, aşım reddi, siparişe ödeme dağıtımı + iptal vetosu (`tests/integration/`).

**Bitti sayılır:** sipariş → teslim → ödeme dağıtımı uçtan uca servis testinde; push.

**Kapsam dışı:** ekranlar (04), stok/depo (kapsam dışı ürün kararı).
