

### 02-talep-teklif — tamam (fe6188b)
- Ne var: calc `procurement.py` (`quantity`, `unit_price`, `line_amount`, `quote_total`, `cheapest`); procurement modülü (tablolar `procurement_request|request_line|quote|quote_line`, göç 0015; belge türü `procurement.request` TLP; servis `create/get/update/submit/list_requests`, `create/get/update/delete_quote`, `list_quotes`, `compare`), uçlar `/api/v1/procurement/requests[/{id}[/submit|/quotes|/comparison]]`, `/quotes[/{id}]`
- Sonraki adımın kullanacağı: `service.compare` → `Comparison`, `PricedQuote`; `request_lines`; izinler `procurement.read|request.write|request.approve|quote.write`
- Çalıştır: uv run pytest -q buildowl/modules/procurement tests/calc/test_procurement.py
- Karar: D-110
- Açık/sorun: talepte tutar yok → tutara bağlı onay kuralı talepte işlemez; menü/ekranlar 04'te
