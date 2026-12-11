

### 01b-firma-ekranlari — tamam (b2b9265)
- Ne var: core dosya deposunda kayıt hedefi (`Attachment.entity/entity_id`, göç 0014; manifest `Attachable`, `Registry.attachable`; `/api/v1/files` `entity`, `entity_id`); supplier `document_owner`, dosyası olan belge silinmez (`document_has_files`); web `app/files/Attachments` (ContextPanel da kullanır), `modules/supplier` (`SupplierList`, `SupplierForm` → `NewSupplier`/`SupplierEdit`, `SupplierDetail`: kişiler, belgeler + dosya); e2e firmayı ekrandan ekler (SQL kalktı), `supplier.e2e.mjs`
- Sonraki adımın kullanacağı: `PARTY_ROLES`, `useRoleLabel`, `Attachments`/`FileTarget`; firma seçici `useParties()` aynı
- Çalıştır: bash scripts/e2e.sh
- Karar: D-109
- Açık/sorun: firma kartı silme/birleştirme yok (yanlış kart → adı düzeltilir); kategori listesi serbest metin
