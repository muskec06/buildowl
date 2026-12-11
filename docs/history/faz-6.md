

### 03b-siparis-odeme — tamam (4ee57a4)
- Ne var: calc `PaymentKind.PURCHASE_ORDER` (`ALLOCATABLE`'a girdi), `PaymentTarget.contract_id` boş olabilir + `order_no`; procurement sağlayıcıları `payment_targets`, `open_targets` (onaylı sipariş, borç = KDV dahil toplam); finance hedef türü `purchase_order`, `finance_allocation.contract_id` boş olabilir (göç 0017, check `contract_unless_order`), veto `on_order_cancelled`; web `targetLabel` sipariş adı; `tests/integration/test_procurement_payments.py`
- Sonraki adımın kullanacağı: `GET /finance/targets` sipariş hedeflerini de döner (`order_no`); `/procurement/orders`, `/deliveries` uçları (ekranlar 04)
- Çalıştır: uv run pytest -q tests/integration/test_procurement_payments.py
- Karar: D-112
- Açık/sorun: nakit akışı (cashflow) sipariş ödemelerini ayrı satırda göstermiyor (yalnız hakediş/avans kuralı); Faz 7 maliyet ile birlikte ele alınır
