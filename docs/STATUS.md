# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-6/01b-firma-ekranlari (pilot kurulum için kullanıcıdan bekleniyor: sunucu/alan adı, SMTP, pilot onay limitleri, uzak yedek hedefi; vitrin onayı D-085)
**Rapor sayacı:** 1/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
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
| 01b-firma-ekranlari | steps/faz-6/01b-firma-ekranlari.md | bekliyor |
| 02-talep-teklif | steps/faz-6/02-talep-teklif.md | bekliyor |
| 03-siparis-teslim | steps/faz-6/03-siparis-teslim.md | bekliyor |
| 04-ekranlar | steps/faz-6/04-ekranlar.md | bekliyor |
| 05-tedarikci-degerlendirme | steps/faz-6/05-tedarikci-degerlendirme.md | bekliyor |

## Devir notları (son 3)

### 01a-firma-karti-api — tamam (679785a)
- Ne var: core `parties.py` (`create_party`, `update_party`, `get_party`, `DuplicatePartyName`), uçlar `POST /api/v1/parties`, `GET|PATCH /api/v1/parties/{id}`, izinler `core.parties.read|write`; supplier modülü (tablolar `supplier_profile|contact|document`, göç 0013; servis `list_suppliers`, `get_supplier`, `put_profile`, kişi/belge CRUD, `categories`, `validity`), uçlar `/api/v1/supplier/...`, menü `/supplier`; `deploy/upgrade.sh` artık `seed` çalıştırır
- Sonraki adımın kullanacağı: `SupplierRow`, `SupplierDetail`, `SupplierDocumentOut.validity`, `ProfileIn`, `ContactIn`, `SupplierDocumentIn`; i18n `supplier.menu`, `error.duplicate_party_name`, `error.document_dates`
- Çalıştır: uv run pytest -q buildowl/modules/supplier tests/db/test_reference_api.py
- Karar: D-108
- Açık/sorun: belge dosyası için core ek hedefi yok (01b); menü "Firmalar" 01b'ye kadar "yapım aşamasında" sayfası açar

### 04c-uctan-uca-kapanis — tamam (ac89771)
- Ne var: `apps/web/e2e/finance.e2e.mjs` (ödeme → dağıtım aşımı engeli → onaya gönder → başka kullanıcı onaylar → sözleşme ayrıntısında ödeme ve "Hakediş ödemeleri"; alınan çek → vadesi geçti → ödendi); Faz 5 raporu; Faz 6 adım dosyaları (`docs/steps/faz-6/`)
- Sonraki adımın kullanacağı: MODULE_GUIDE + `new-module`; sağlayıcı kalıbı (D-103), web yuvası (D-107), `tests/integration/conftest.py`
- Çalıştır: bash scripts/e2e.sh
- Açık/sorun: e2e dosyaları alfabetik sırayla birbirine bağlı (contract → dashboard → finance)

### 04b-cek-ekranlari — tamam (290187f)
- Ne var: web finance `ChequeList` (yön/durum/vade/vadesi geçen süzgeci), `ChequeForm.NewCheque` (+ `useChequePayments`), `ChequeDetail` (durum geçmişi, sonraki durum düğmeleri, ciroda alan firma + ödeme), `parts.ChequeStatusBadge`, `sections.ContractPayments`; `app/slots.tsx` (`Slot`, `SectionProps`) + `MODULE_SECTIONS`; sözleşme ayrıntısında `<Slot name="contract.detail">`; API ödeme listesine `contract_id` süzgeci; menü "Çekler"
- Sonraki adımın kullanacağı: rotalar `/finance`, `/finance/payments/:id`, `/finance/cheques[/new|/:id]`; `finance.test.tsx` fetch kalıbı
- Çalıştır: cd apps/web && pnpm test -- finance
- Karar: D-107
- Açık/sorun: çek formunda firma seçimi (Radix Select) vitest'te seçilemiyor → kayıt akışı e2e'de (04c); 04b ikiye bölündü, e2e + faz kapanışı 04c

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
