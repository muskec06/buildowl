# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-6/03-siparis-teslim (pilot kurulum için kullanıcıdan bekleniyor: sunucu/alan adı, SMTP, pilot onay limitleri, uzak yedek hedefi; vitrin onayı D-085)
**Rapor sayacı:** 3/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-11-faz-5-faz-sonu.md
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
| 6 | Procurement + Supplier | 6 | aktif |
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
| 03-siparis-teslim | steps/faz-6/03-siparis-teslim.md | bekliyor |
| 04-ekranlar | steps/faz-6/04-ekranlar.md | bekliyor |
| 05-tedarikci-degerlendirme | steps/faz-6/05-tedarikci-degerlendirme.md | bekliyor |

## Devir notları (son 3)

### 02-talep-teklif — tamam (fe6188b)
- Ne var: calc `procurement.py` (`quantity`, `unit_price`, `line_amount`, `quote_total`, `cheapest`); procurement modülü (tablolar `procurement_request|request_line|quote|quote_line`, göç 0015; belge türü `procurement.request` TLP; servis `create/get/update/submit/list_requests`, `create/get/update/delete_quote`, `list_quotes`, `compare`), uçlar `/api/v1/procurement/requests[/{id}[/submit|/quotes|/comparison]]`, `/quotes[/{id}]`
- Sonraki adımın kullanacağı: `service.compare` → `Comparison`, `PricedQuote`; `request_lines`; izinler `procurement.read|request.write|request.approve|quote.write`
- Çalıştır: uv run pytest -q buildowl/modules/procurement tests/calc/test_procurement.py
- Karar: D-110
- Açık/sorun: talepte tutar yok → tutara bağlı onay kuralı talepte işlemez; menü/ekranlar 04'te

### 01b-firma-ekranlari — tamam (b2b9265)
- Ne var: core dosya deposunda kayıt hedefi (`Attachment.entity/entity_id`, göç 0014; manifest `Attachable`, `Registry.attachable`; `/api/v1/files` `entity`, `entity_id`); supplier `document_owner`, dosyası olan belge silinmez (`document_has_files`); web `app/files/Attachments` (ContextPanel da kullanır), `modules/supplier` (`SupplierList`, `SupplierForm` → `NewSupplier`/`SupplierEdit`, `SupplierDetail`: kişiler, belgeler + dosya); e2e firmayı ekrandan ekler (SQL kalktı), `supplier.e2e.mjs`
- Sonraki adımın kullanacağı: `PARTY_ROLES`, `useRoleLabel`, `Attachments`/`FileTarget`; firma seçici `useParties()` aynı
- Çalıştır: bash scripts/e2e.sh
- Karar: D-109
- Açık/sorun: firma kartı silme/birleştirme yok (yanlış kart → adı düzeltilir); kategori listesi serbest metin

### 01a-firma-karti-api — tamam (679785a)
- Ne var: core `parties.py` (`create_party`, `update_party`, `get_party`, `DuplicatePartyName`), uçlar `POST /api/v1/parties`, `GET|PATCH /api/v1/parties/{id}`, izinler `core.parties.read|write`; supplier modülü (tablolar `supplier_profile|contact|document`, göç 0013; servis `list_suppliers`, `get_supplier`, `put_profile`, kişi/belge CRUD, `categories`, `validity`), uçlar `/api/v1/supplier/...`, menü `/supplier`; `deploy/upgrade.sh` artık `seed` çalıştırır
- Sonraki adımın kullanacağı: `SupplierRow`, `SupplierDetail`, `SupplierDocumentOut.validity`, `ProfileIn`, `ContactIn`, `SupplierDocumentIn`; i18n `supplier.menu`, `error.duplicate_party_name`, `error.document_dates`
- Çalıştır: uv run pytest -q buildowl/modules/supplier tests/db/test_reference_api.py
- Karar: D-108
- Açık/sorun: belge dosyası için core ek hedefi yok (01b); menü "Firmalar" 01b'ye kadar "yapım aşamasında" sayfası açar

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
