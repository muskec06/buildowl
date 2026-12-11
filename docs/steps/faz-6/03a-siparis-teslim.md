# Faz 6 / 03a — Sipariş ve teslim

**Oku:** 02 devir notu; PROJECT.md bölüm 6 maliyet formülü (taahhüt/gerçekleşen; grep); D-103.

**Amaç:** Tekliften sipariş, kısmi teslim. (Ödemenin siparişe dağıtılması 03b'de.)

**Yapılacaklar**
- Belge türü `procurement.order` (SPR, onay akışı): teklif seçilerek (satırlar ve fiyatlar
  kopyalanır) veya doğrudan; satır miktarı ≤ talep (uyarı). Delivery (teslim, kayıt): tarih,
  irsaliye no, satır başına teslim miktarı; teslim > sipariş ret; açık miktar calc'ta.
- (03b) Finance dağıtımı: hedef türü `purchase_order` açılır — procurement sağlayıcısı
  `finance.payment_targets` / `finance.open_targets` sipariş borcunu (onaylı sipariş KDV dahil
  toplamı) verir; canlı ödemesi olan sipariş iptal edilemez (finance vetosu, D-103 kalıbı).
- Olaylar `procurement.order.approved|cancelled`, `procurement.delivery.recorded` (Faz 7 cost dinler).
- Testler: kısmi teslim, aşım reddi, teslimi olan sipariş iptal vetosu (modül testleri).

**Bitti sayılır:** sipariş → onay → kısmi teslim → aşım reddi otomatik testte; push.

**Kapsam dışı:** finance dağıtımı ve vetosu (03b), ekranlar (04), stok/depo (kapsam dışı ürün kararı).
