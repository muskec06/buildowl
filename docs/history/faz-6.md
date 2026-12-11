

### 03b-siparis-odeme — tamam (4ee57a4)
- Ne var: calc `PaymentKind.PURCHASE_ORDER` (`ALLOCATABLE`'a girdi), `PaymentTarget.contract_id` boş olabilir + `order_no`; procurement sağlayıcıları `payment_targets`, `open_targets` (onaylı sipariş, borç = KDV dahil toplam); finance hedef türü `purchase_order`, `finance_allocation.contract_id` boş olabilir (göç 0017, check `contract_unless_order`), veto `on_order_cancelled`; web `targetLabel` sipariş adı; `tests/integration/test_procurement_payments.py`
- Sonraki adımın kullanacağı: `GET /finance/targets` sipariş hedeflerini de döner (`order_no`); `/procurement/orders`, `/deliveries` uçları (ekranlar 04)
- Çalıştır: uv run pytest -q tests/integration/test_procurement_payments.py
- Karar: D-112
- Açık/sorun: nakit akışı (cashflow) sipariş ödemelerini ayrı satırda göstermiyor (yalnız hakediş/avans kuralı); Faz 7 maliyet ile birlikte ele alınır

### 04a-talep-teklif-ekranlari — tamam (500467c)
- Ne var: menü "Satın alma" `/procurement` (order 25; saha rolü de görür); web `modules/procurement`: `RequestList`, `RequestForm` (`NewRequest`, `RequestEdit`, `useRequest`; kalem tablosu, gider türü seçici), `RequestDetail` (belge başlığı; onaylıysa `Quotes`), `Quotes` (teklif formu: firma, tarih, KDV, satır birim fiyatı 4 hane; karşılaştırma tablosu: satırda en düşük, en uygun/eksik teklif, "Siparişe dönüştür", sil), `OrderDetail` (temel: satırlar, teslim alınan/kalan), `parts` (`QuantityText`, `PriceText`, `VAT_RATES`); `useCostCodes().codes`
- Sonraki adımın kullanacağı: `useOrder(id)`, `OrderDetail` (teslim girişi buraya), `QuantityText`, `DOC_STATUSES`
- Çalıştır: cd apps/web && pnpm test -- procurement
- Açık/sorun: teklif düzenleme ekranı yok (sil + yeniden gir); 04 ikiye bölündü, sipariş listesi/teslim/yuva/pano/e2e 04b

### 04b-siparis-ekranlari — tamam (c3bf8b5)
- Ne var: menü "Siparişler" `/procurement/orders`; web `OrderList`, `OrderForm` (`NewOrder` doğrudan sipariş, `OrderEdit`: tekliften gelende yalnız miktar/tarih), `Deliveries` (teslim girişi: açık miktar, aşım engeli; teslimler tablosu), `sections.SupplierOrders` (yuva `supplier.detail`, firma ayrıntısında proje siparişleri), `widgets.OpenOrders` (pano: teslim bekleyen/gecikmiş, `GET /procurement/open-orders`); `DocumentHeader amountless` (tutarsız belge türü); e2e `procurement.e2e.mjs` (talep → onay → iki teklif → karşılaştır → sipariş → onay → kısmi teslim → ödeme → firma sayfası)
- Sonraki adımın kullanacağı: `service.list_orders(party_id)`, `list_deliveries`, `OrderState.fully_delivered`, `open_orders`; yuva `supplier.detail`
- Çalıştır: bash scripts/e2e.sh
- Açık/sorun: finance e2e'deki çek bildirimi bir kez çift göründü (`.first()` ile sağlamlaştırıldı)

### 05a-tedarikci-degerlendirme — tamam (3c5aef4)
- Ne var: calc `supplier.py` (`score`, `average`, `overall_average`, `criterion_averages`, `OrderDelivery`, `days_late`, `delivery_record`); supplier `supplier_evaluation` (göç 0018; puanlar JSONB, isteğe bağlı core belge, değerlendiren), izin `supplier.evaluate`, ölçütler kuruluş parametresi `supplier.criteria` (yoksa quality,time,price,communication; etiket i18n `supplier.criterion.<kod>`), uçlar `GET|POST /supplier/suppliers/{id}/evaluations`, `DELETE /supplier/evaluations/{id}`; procurement sağlayıcısı `supplier.order_deliveries` (teslim performansı); web `supplier/Evaluations` (puan özeti, teslim performansı, geçmiş, değerlendirme formu); e2e değerlendirme
- Sonraki adımın kullanacağı: faz kapanışı için tüm devir notları; Faz 7 girdileri: `procurement.delivery.recorded`, `service.order_total`, finance `contract.payments`
- Çalıştır: uv run pytest -q buildowl/modules/supplier tests/integration/test_supplier_delivery_record.py
- Karar: D-113
- Açık/sorun: değerlendirmede belge seçici ekranda yok (API alır); 05 ikiye bölündü, faz kapanışı 05b

### 05b-faz-kapanisi — tamam (2ab80a6)
- Ne var: docs/reports/2026-12-11-faz-6-faz-sonu.md; Faz 7 adım dosyaları docs/steps/faz-7/ (01-butce, 02-sozlesmesiz-gider, 03-proje-maliyet-ozeti, 04-maliyet-panosu); Faz 6 tablosu ve eski notlar docs/history/faz-6.md
- Sonraki adımın kullanacağı: `new-module cost`; maliyet girdileri contract (güncel bedel, brüt hakediş), procurement (`order_total`, teslimler, `procurement.delivery.recorded`), finance ödemeleri — sağlayıcılarla (D-103)
- Çalıştır: bash scripts/e2e.sh
- Açık/sorun: pilot kurulum bilgileri ve vitrin onayı (D-085) kullanıcıdan bekleniyor

## Faz 6 — Procurement + Supplier

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01a-firma-karti-api | steps/faz-6/01a-firma-karti-api.md | tamam |
| 01b-firma-ekranlari | steps/faz-6/01b-firma-ekranlari.md | tamam |
| 02-talep-teklif | steps/faz-6/02-talep-teklif.md | tamam |
| 03a-siparis-teslim | steps/faz-6/03a-siparis-teslim.md | tamam |
| 03b-siparis-odeme | steps/faz-6/03b-siparis-odeme.md | tamam |
| 04a-talep-teklif-ekranlari | steps/faz-6/04a-talep-teklif-ekranlari.md | tamam |
| 04b-siparis-ekranlari | steps/faz-6/04b-siparis-ekranlari.md | tamam |
| 05a-tedarikci-degerlendirme | steps/faz-6/05a-tedarikci-degerlendirme.md | tamam |
| 05b-faz-kapanisi | steps/faz-6/05b-faz-kapanisi.md | tamam |
