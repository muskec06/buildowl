# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-1/05-bildirim
**Rapor sayacı:** 0/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-09-faz-1-ara.md
**Tamamlanan fazlar:** Faz 0 (2026-12-09)

## Fazlar

| Faz | Ad | Adım | Durum |
| --- | --- | --- | --- |
| 0 | Temel | 6 | tamam |
| 1 | Platform | 5 | aktif |
| 2 | Contract API | 3 | bekliyor |
| 3 | Web temel | 7 | bekliyor |
| 4 | Pilot kurulum | 3 | bekliyor |
| 5 | Finance | 4 | bekliyor |
| 6 | Procurement + Supplier | 5 | bekliyor |
| 7 | Cost | 4 | bekliyor |
| 8 | Site + mobil | 5 | bekliyor |
| 9 | Schedule + Contract+ | 5 | bekliyor |
| 10 | Ops+ | 3 | bekliyor |
| 11 | Assistant | 4 | bekliyor |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 1 — Platform

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-kimlik-rol | steps/faz-1/01-kimlik-rol.md | tamam |
| 02-belge-altyapisi | steps/faz-1/02-belge-altyapisi.md | tamam |
| 03-dosya-deposu | steps/faz-1/03-dosya-deposu.md | tamam |
| 04-onay-akisi | steps/faz-1/04-onay-akisi.md | tamam |
| 05-bildirim | steps/faz-1/05-bildirim.md | bekliyor |

## Devir notları (son 3)

### 04-onay-akisi — tamam (0b31ebf)
- Ne var: core/approvals.py (`RuleSpec`, `set_rules`, `applies`, `open_round`, `decide`, `current_step`, `participants`, `pending_for_user`), modeller `ApprovalRule`, `ApprovalStep`, `Document.amount/approval_round`; documents `submit(amount=)`, `approve(note=)`, `import_approved`; contract `submit_claim`, `submit_contract`; `import-xlsx --approve`; göç 0007
- Sonraki adımın kullanacağı: bildirim alıcıları `approvals.pending_for_user` / `current_step().role_ids`; olaylar `<tür>.submitted/approved/returned`
- Çalıştır: uv run pytest -q tests/db/test_approvals.py
- Karar: D-065..D-070 (D-059 kapandı; D-023/D-059 arşive taşındı)
- Açık/sorun: onay hataları (SegregationOfDuties, NotEligible, AmountRequired) için HTTP eşlemesi Faz 2 API'de; GitHub Actions faturalandırma

### 03-dosya-deposu — tamam (70b4adf)
- Ne var: core/storage.py (`ObjectStore`, `MemoryStore`, `LocalDiskStore`, `S3Store`, `make_store`), core/filetypes.py (`sniff`, `process_image`), core/files.py (`upload`, `list_attachments`, `read`, `delete`, `purge`), core/api/files.py (`/api/v1/files`), model `Attachment`; göç 0006
- Sonraki adımın kullanacağı: onay ekranı ekleri `files.list_attachments(document_id=)` ile alır; `documents.require_read/require_write`
- Çalıştır: uv run pytest -q tests/db/test_files.py tests/core/test_storage_filetypes.py
- Karar: D-060..D-064
- Açık/sorun: HEIC yok (Faz 8); virüs taraması yok; GitHub Actions faturalandırma

### 02-belge-altyapisi — tamam (a4bd7e1)
- Ne var: core/documents.py (`create_document`, `get_document`, `submit`, `approve`, `return_to_draft`, `cancel`, `correct`, `add_comment`, `set_tags`, `link`, `history`, `next_number`, flush koruması), core/models.py (`Document`, `NumberSeries`, `DocumentComment`, `DocumentLink`), registry `DocumentType(table, write_permission, approve_permission)`; göç 0005
- Sonraki adımın kullanacağı: ekler belgeye `Document.id` ile bağlanabilir; görmek için `_read` kuralı (modül `.read` veya tür izni); onay akışı `docs.approve`'u kurallarla saracak
- Çalıştır: uv run pytest -q tests/db/test_documents.py
- Karar: D-053..D-059
- Açık/sorun: Faz 0'da yerel DB'ye aktarılan kayıtların belge satırı yok (yalnız yerel; kurulum temiz başlar)

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
