# Faz 1 — Platform: arşivlenmiş devir notları

## Adım tablosu (faz sonu)

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-kimlik-rol | steps/faz-1/01-kimlik-rol.md | tamam |
| 02-belge-altyapisi | steps/faz-1/02-belge-altyapisi.md | tamam |
| 03-dosya-deposu | steps/faz-1/03-dosya-deposu.md | tamam |
| 04-onay-akisi | steps/faz-1/04-onay-akisi.md | tamam |
| 05-bildirim | steps/faz-1/05-bildirim.md | tamam |

## Devir notları

### 01-kimlik-rol — tamam (339d3e9)
- Ne var: core/auth/ (passwords, totp, tokens, provider: `LocalAuthProvider`, `AuthProvider`), core/permissions.py (`load_context`, `mask_amounts`, `AMOUNT`, `CORE_PERMISSIONS`), core/api/ (deps: `SessionDep`, `UserDep`, `ContextDep`; auth router), buildowl/app.py (`create_app`), core/users.py (`create_user`); göç 0004
- Sonraki adımın kullanacağı: servislerde `require(ctx, ...)`; HTTP'de `ContextDep`; tutar alanları `Annotated[Decimal | None, AMOUNT]` + `mask_amounts`; açık denetim için `record_event`
- Çalıştır: BUILDOWL_COOKIE_SECURE=0 uv run buildowl api (önce create-user)
- Karar: D-047..D-052
- Açık/sorun: modül API yönlendirmesi manifestten yok (Faz 2); TOTP sırrı şifresiz (D-052); GitHub Actions faturalandırma

### 02-belge-altyapisi — tamam (a4bd7e1)
- Ne var: core/documents.py (`create_document`, `get_document`, `submit`, `approve`, `return_to_draft`, `cancel`, `correct`, `add_comment`, `set_tags`, `link`, `history`, `next_number`, flush koruması), core/models.py (`Document`, `NumberSeries`, `DocumentComment`, `DocumentLink`), registry `DocumentType(table, write_permission, approve_permission)`; göç 0005
- Sonraki adımın kullanacağı: ekler belgeye `Document.id` ile bağlanabilir; görmek için `_read` kuralı (modül `.read` veya tür izni); onay akışı `docs.approve`'u kurallarla saracak
- Çalıştır: uv run pytest -q tests/db/test_documents.py
- Karar: D-053..D-059
- Açık/sorun: Faz 0'da yerel DB'ye aktarılan kayıtların belge satırı yok (yalnız yerel; kurulum temiz başlar)

### 03-dosya-deposu — tamam (70b4adf)
- Ne var: core/storage.py (`ObjectStore`, `MemoryStore`, `LocalDiskStore`, `S3Store`, `make_store`), core/filetypes.py (`sniff`, `process_image`), core/files.py (`upload`, `list_attachments`, `read`, `delete`, `purge`), core/api/files.py (`/api/v1/files`), model `Attachment`; göç 0006
- Sonraki adımın kullanacağı: onay ekranı ekleri `files.list_attachments(document_id=)` ile alır; `documents.require_read/require_write`
- Çalıştır: uv run pytest -q tests/db/test_files.py tests/core/test_storage_filetypes.py
- Karar: D-060..D-064
- Açık/sorun: HEIC yok (Faz 8); virüs taraması yok; GitHub Actions faturalandırma

### 04-onay-akisi — tamam (0b31ebf)
- Ne var: core/approvals.py (`RuleSpec`, `set_rules`, `applies`, `open_round`, `decide`, `current_step`, `participants`, `pending_for_user`), modeller `ApprovalRule`, `ApprovalStep`, `Document.amount/approval_round`; documents `submit(amount=)`, `approve(note=)`, `import_approved`; contract `submit_claim`, `submit_contract`; `import-xlsx --approve`; göç 0007
- Sonraki adımın kullanacağı: bildirim alıcıları `approvals.pending_for_user` / `current_step().role_ids`; olaylar `<tür>.submitted/approved/returned`
- Çalıştır: uv run pytest -q tests/db/test_approvals.py
- Karar: D-065..D-070 (D-059 kapandı; D-023/D-059 arşive taşındı)
- Açık/sorun: onay hataları (SegregationOfDuties, NotEligible, AmountRequired) için HTTP eşlemesi Faz 2 API'de; GitHub Actions faturalandırma

### 05-bildirim — tamam (69043b7)
- Ne var: core/notifications.py (`notify`, `NotificationChannel`, `register_channel`, `list_for_user`, `mark_read`, `preferences`, `set_preference`), core/i18n (tr/en, `translate`), core/api/notifications.py, olay yolu `*.<sonek>`, approvals `eligible_users`, `STEP_READY`; göç 0008; Faz 2 adım dosyaları, Faz 1 raporu
- Sonraki adımın kullanacağı: imleç kalıbı `notifications._encode/_decode` ortak API'ye taşınabilir; test senaryosu `tests/db/approval_fixtures.py` (`actors`, `submitted`)
- Çalıştır: uv run pytest -q tests/db/test_notifications.py
- Karar: D-071..D-074
- Açık/sorun: e-posta kanalı (SMTP dış hizmet kararı); GitHub Actions faturalandırma
