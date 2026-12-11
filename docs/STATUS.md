# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-6/05-tedarikci-degerlendirme (pilot kurulum için kullanıcıdan bekleniyor: sunucu/alan adı, SMTP, pilot onay limitleri, uzak yedek hedefi; vitrin onayı D-085)
**Rapor sayacı:** 3/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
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
| 6 | Procurement + Supplier | 8 | aktif |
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
| 04a-talep-teklif-ekranlari | steps/faz-6/04a-talep-teklif-ekranlari.md | tamam |
| 04b-siparis-ekranlari | steps/faz-6/04b-siparis-ekranlari.md | tamam |
| 05-tedarikci-degerlendirme | steps/faz-6/05-tedarikci-degerlendirme.md | bekliyor |

## Devir notları (son 3)

### 04b-siparis-ekranlari — tamam (c3bf8b5)
- Ne var: menü "Siparişler" `/procurement/orders`; web `OrderList`, `OrderForm` (`NewOrder` doğrudan sipariş, `OrderEdit`: tekliften gelende yalnız miktar/tarih), `Deliveries` (teslim girişi: açık miktar, aşım engeli; teslimler tablosu), `sections.SupplierOrders` (yuva `supplier.detail`, firma ayrıntısında proje siparişleri), `widgets.OpenOrders` (pano: teslim bekleyen/gecikmiş, `GET /procurement/open-orders`); `DocumentHeader amountless` (tutarsız belge türü); e2e `procurement.e2e.mjs` (talep → onay → iki teklif → karşılaştır → sipariş → onay → kısmi teslim → ödeme → firma sayfası)
- Sonraki adımın kullanacağı: `service.list_orders(party_id)`, `list_deliveries`, `OrderState.fully_delivered`, `open_orders`; yuva `supplier.detail`
- Çalıştır: bash scripts/e2e.sh
- Açık/sorun: finance e2e'deki çek bildirimi bir kez çift göründü (`.first()` ile sağlamlaştırıldı)

### 04a-talep-teklif-ekranlari — tamam (500467c)
- Ne var: menü "Satın alma" `/procurement` (order 25; saha rolü de görür); web `modules/procurement`: `RequestList`, `RequestForm` (`NewRequest`, `RequestEdit`, `useRequest`; kalem tablosu, gider türü seçici), `RequestDetail` (belge başlığı; onaylıysa `Quotes`), `Quotes` (teklif formu: firma, tarih, KDV, satır birim fiyatı 4 hane; karşılaştırma tablosu: satırda en düşük, en uygun/eksik teklif, "Siparişe dönüştür", sil), `OrderDetail` (temel: satırlar, teslim alınan/kalan), `parts` (`QuantityText`, `PriceText`, `VAT_RATES`); `useCostCodes().codes`
- Sonraki adımın kullanacağı: `useOrder(id)`, `OrderDetail` (teslim girişi buraya), `QuantityText`, `DOC_STATUSES`
- Çalıştır: cd apps/web && pnpm test -- procurement
- Açık/sorun: teklif düzenleme ekranı yok (sil + yeniden gir); 04 ikiye bölündü, sipariş listesi/teslim/yuva/pano/e2e 04b

### 03b-siparis-odeme — tamam (4ee57a4)
- Ne var: calc `PaymentKind.PURCHASE_ORDER` (`ALLOCATABLE`'a girdi), `PaymentTarget.contract_id` boş olabilir + `order_no`; procurement sağlayıcıları `payment_targets`, `open_targets` (onaylı sipariş, borç = KDV dahil toplam); finance hedef türü `purchase_order`, `finance_allocation.contract_id` boş olabilir (göç 0017, check `contract_unless_order`), veto `on_order_cancelled`; web `targetLabel` sipariş adı; `tests/integration/test_procurement_payments.py`
- Sonraki adımın kullanacağı: `GET /finance/targets` sipariş hedeflerini de döner (`order_no`); `/procurement/orders`, `/deliveries` uçları (ekranlar 04)
- Çalıştır: uv run pytest -q tests/integration/test_procurement_payments.py
- Karar: D-112
- Açık/sorun: nakit akışı (cashflow) sipariş ödemelerini ayrı satırda göstermiyor (yalnız hakediş/avans kuralı); Faz 7 maliyet ile birlikte ele alınır

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
