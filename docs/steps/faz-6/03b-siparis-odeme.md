# Faz 6 / 03b — Siparişe ödeme dağıtımı

**Oku:** 03a devir notu; D-103; `buildowl/calc/payment.py` (`PaymentTarget`, `PaymentKind`);
contract `payment_targets` / `open_targets` (örnek sağlayıcı).

**Amaç:** Ödemenin onaylı siparişe dağıtılması; canlı ödemesi olan siparişin iptal edilememesi.

**Yapılacaklar**
- calc: `PaymentKind.PURCHASE_ORDER`; `PaymentTarget.contract_id` siparişte boş olabilir.
- procurement sağlayıcıları `finance.payment_targets` / `finance.open_targets`: onaylı (iptal
  edilmemiş) siparişin borcu = KDV dahil toplam (`service.order_total`), firma + proje eşleşir.
- finance: dağıtım hedefi `purchase_order` (şema, `open_targets` birleşimi), iptal vetosu
  `procurement.order.cancelled` dinlenir (canlı ödemesi olan sipariş iptal edilemez).
- Testler (`tests/integration/`): sipariş → teslim → ödeme dağıtımı uçtan uca; iptal vetosu.

**Bitti sayılır:** sipariş → teslim → ödeme dağıtımı uçtan uca servis testinde; push.

**Kapsam dışı:** ekranlar (04), stok/depo.
