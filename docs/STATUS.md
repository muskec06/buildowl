# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-6/04-ekranlar (pilot kurulum için kullanıcıdan bekleniyor: sunucu/alan adı, SMTP, pilot onay limitleri, uzak yedek hedefi; vitrin onayı D-085)
**Rapor sayacı:** 1/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-11-faz-6-ara.md
**Tamamlanan fazlar:** Faz 0, Faz 1, Faz 2, Faz 3, Faz 4 (2026-12-09), Faz 5 (2026-12-11)

## Fazlar

| Faz | Ad | Adım | Durum |
| --- | --- | --- | --- |
| 0 | Temel | 6 | tamam |
| 1 | Platform | 5 | tamam |
| 2 | Contract API | 3 | tamam |
| 3 | Web temel | 11 | tamam |
| 4 | Pilot kurulum | 3 | tamam |
| 5 | Finance | 6 | tamam |
| 6 | Procurement + Supplier | 7 | aktif |
| 7 | Cost | 4 | bekliyor |
| 8 | Site + mobil | 5 | bekliyor |
| 9 | Schedule + Contract+ | 5 | bekliyor |
| 10 | Ops+ | 3 | bekliyor |
| 11 | Assistant | 4 | bekliyor |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 6 — Procurement + Supplier

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01a-firma-karti-api | steps/faz-6/01a-firma-karti-api.md | tamam |
| 01b-firma-ekranlari | steps/faz-6/01b-firma-ekranlari.md | tamam |
| 02-talep-teklif | steps/faz-6/02-talep-teklif.md | tamam |
| 03a-siparis-teslim | steps/faz-6/03a-siparis-teslim.md | tamam |
| 03b-siparis-odeme | steps/faz-6/03b-siparis-odeme.md | tamam |
| 04-ekranlar | steps/faz-6/04-ekranlar.md | bekliyor |
| 05-tedarikci-degerlendirme | steps/faz-6/05-tedarikci-degerlendirme.md | bekliyor |

## Devir notları (son 3)

### 03b-siparis-odeme — tamam (4ee57a4)
- Ne var: calc `PaymentKind.PURCHASE_ORDER` (`ALLOCATABLE`'a girdi), `PaymentTarget.contract_id` boş olabilir + `order_no`; procurement sağlayıcıları `payment_targets`, `open_targets` (onaylı sipariş, borç = KDV dahil toplam); finance hedef türü `purchase_order`, `finance_allocation.contract_id` boş olabilir (göç 0017, check `contract_unless_order`), veto `on_order_cancelled`; web `targetLabel` sipariş adı; `tests/integration/test_procurement_payments.py`
- Sonraki adımın kullanacağı: `GET /finance/targets` sipariş hedeflerini de döner (`order_no`); `/procurement/orders`, `/deliveries` uçları (ekranlar 04)
- Çalıştır: uv run pytest -q tests/integration/test_procurement_payments.py
- Karar: D-112
- Açık/sorun: nakit akışı (cashflow) sipariş ödemelerini ayrı satırda göstermiyor (yalnız hakediş/avans kuralı); Faz 7 maliyet ile birlikte ele alınır

### 03a-siparis-teslim — tamam (6596631)
- Ne var: calc `open_quantity`, `delivery_fits`, `exceeds_request`, `quantity_total`; procurement sipariş (`procurement.order` SPR, tutar = KDV dahil toplam; tekliften kopya veya doğrudan; taslakta miktar düzeltme, talep aşımı uyarısı) + teslim (kayıt, onaylı siparişe, aşım reddi, satır kilidi), olay `procurement.delivery.recorded`, teslimi olan sipariş iptal vetosu, siparişli teklif değişmez (`quote_ordered`); göç 0016; uçlar `/orders[/{id}[/submit|/deliveries]]`, `/deliveries`
- Sonraki adımın kullanacağı: `service.order_total(lines)`, `get_order` → `OrderState(total, fully_delivered)`, `order_lines`, `ORDER_DOC`
- Çalıştır: uv run pytest -q buildowl/modules/procurement
- Karar: D-111
- Açık/sorun: teslim silme/düzeltme yok (yanlış teslim → destek); 03 ikiye bölündü, finance dağıtımı 03b

### 02-talep-teklif — tamam (fe6188b)
- Ne var: calc `procurement.py` (`quantity`, `unit_price`, `line_amount`, `quote_total`, `cheapest`); procurement modülü (tablolar `procurement_request|request_line|quote|quote_line`, göç 0015; belge türü `procurement.request` TLP; servis `create/get/update/submit/list_requests`, `create/get/update/delete_quote`, `list_quotes`, `compare`), uçlar `/api/v1/procurement/requests[/{id}[/submit|/quotes|/comparison]]`, `/quotes[/{id}]`
- Sonraki adımın kullanacağı: `service.compare` → `Comparison`, `PricedQuote`; `request_lines`; izinler `procurement.read|request.write|request.approve|quote.write`
- Çalıştır: uv run pytest -q buildowl/modules/procurement tests/calc/test_procurement.py
- Karar: D-110
- Açık/sorun: talepte tutar yok → tutara bağlı onay kuralı talepte işlemez; menü/ekranlar 04'te

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
