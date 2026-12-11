

### 03a-siparis-teslim — tamam (6596631)
- Ne var: calc `open_quantity`, `delivery_fits`, `exceeds_request`, `quantity_total`; procurement sipariş (`procurement.order` SPR, tutar = KDV dahil toplam; tekliften kopya veya doğrudan; taslakta miktar düzeltme, talep aşımı uyarısı) + teslim (kayıt, onaylı siparişe, aşım reddi, satır kilidi), olay `procurement.delivery.recorded`, teslimi olan sipariş iptal vetosu, siparişli teklif değişmez (`quote_ordered`); göç 0016; uçlar `/orders[/{id}[/submit|/deliveries]]`, `/deliveries`
- Sonraki adımın kullanacağı: `service.order_total(lines)`, `get_order` → `OrderState(total, fully_delivered)`, `order_lines`, `ORDER_DOC`
- Çalıştır: uv run pytest -q buildowl/modules/procurement
- Karar: D-111
- Açık/sorun: teslim silme/düzeltme yok (yanlış teslim → destek); 03 ikiye bölündü, finance dağıtımı 03b
