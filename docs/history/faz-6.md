# Faz 6 — eski devir notları

### 01a-firma-karti-api — tamam (679785a)
- Ne var: core `parties.py` (`create_party`, `update_party`, `get_party`, `DuplicatePartyName`), uçlar `POST /api/v1/parties`, `GET|PATCH /api/v1/parties/{id}`, izinler `core.parties.read|write`; supplier modülü (tablolar `supplier_profile|contact|document`, göç 0013; servis `list_suppliers`, `get_supplier`, `put_profile`, kişi/belge CRUD, `categories`, `validity`), uçlar `/api/v1/supplier/...`, menü `/supplier`; `deploy/upgrade.sh` artık `seed` çalıştırır
- Sonraki adımın kullanacağı: `SupplierRow`, `SupplierDetail`, `SupplierDocumentOut.validity`, `ProfileIn`, `ContactIn`, `SupplierDocumentIn`; i18n `supplier.menu`, `error.duplicate_party_name`, `error.document_dates`
- Çalıştır: uv run pytest -q buildowl/modules/supplier tests/db/test_reference_api.py
- Karar: D-108
- Açık/sorun: belge dosyası için core ek hedefi yok (01b); menü "Firmalar" 01b'ye kadar "yapım aşamasında" sayfası açar
