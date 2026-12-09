# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-2/02-hakedis
**Rapor sayacı:** 1/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-09-faz-1-faz-sonu.md
**Tamamlanan fazlar:** Faz 0 (2026-12-09), Faz 1 (2026-12-09)

## Fazlar

| Faz | Ad | Adım | Durum |
| --- | --- | --- | --- |
| 0 | Temel | 6 | tamam |
| 1 | Platform | 5 | tamam |
| 2 | Contract API | 3 | aktif |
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

## Faz 2 — Contract API

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-sozlesme | steps/faz-2/01-sozlesme.md | tamam |
| 02-hakedis | steps/faz-2/02-hakedis.md | bekliyor |
| 03-ozet | steps/faz-2/03-ozet.md | bekliyor |

## Devir notları (son 3)

### 01-sozlesme — tamam (58a8203)
- Ne var: core/api/common.py (`install_errors`, `ERRORS`, `ApiError`, `Page`, `encode_cursor/decode_cursor`, `IdempotencyDep`, `module_gate`), core/api/documents.py (`DocumentOut`, `document_out`, onay/ret/iptal/yorum/geçmiş, `/approvals/pending`), `Manifest.router`; contract api.py + service (`list_contracts`, `get_contract`, `update_contract`, `correct_contract`); göç 0009
- Sonraki adımın kullanacağı: hakediş uçları aynı kalıp (api.py `_out`, `idem.remember`); test fikstürleri `api`, `login` (tests/db/fixtures.py), `actors`
- Çalıştır: uv run pytest -q buildowl/modules/contract/tests/test_api.py
- Karar: D-075..D-078
- Açık/sorun: hakedişi olan sözleşmenin iptali engellenmiyor (ortak iptal ucu) → 02'de kural; GitHub Actions faturalandırma

### 05-bildirim — tamam (69043b7)
- Ne var: core/notifications.py (`notify`, `NotificationChannel`, `register_channel`, `list_for_user`, `mark_read`, `preferences`, `set_preference`), core/i18n (tr/en, `translate`), core/api/notifications.py, olay yolu `*.<sonek>`, approvals `eligible_users`, `STEP_READY`; göç 0008; Faz 2 adım dosyaları, Faz 1 raporu
- Sonraki adımın kullanacağı: imleç kalıbı `notifications._encode/_decode` ortak API'ye taşınabilir; test senaryosu `tests/db/approval_fixtures.py` (`actors`, `submitted`)
- Çalıştır: uv run pytest -q tests/db/test_notifications.py
- Karar: D-071..D-074
- Açık/sorun: e-posta kanalı (SMTP dış hizmet kararı); GitHub Actions faturalandırma

### 04-onay-akisi — tamam (0b31ebf)
- Ne var: core/approvals.py (`RuleSpec`, `set_rules`, `applies`, `open_round`, `decide`, `current_step`, `participants`, `pending_for_user`), modeller `ApprovalRule`, `ApprovalStep`, `Document.amount/approval_round`; documents `submit(amount=)`, `approve(note=)`, `import_approved`; contract `submit_claim`, `submit_contract`; `import-xlsx --approve`; göç 0007
- Sonraki adımın kullanacağı: bildirim alıcıları `approvals.pending_for_user` / `current_step().role_ids`; olaylar `<tür>.submitted/approved/returned`
- Çalıştır: uv run pytest -q tests/db/test_approvals.py
- Karar: D-065..D-070 (D-059 kapandı; D-023/D-059 arşive taşındı)
- Açık/sorun: onay hataları (SegregationOfDuties, NotEligible, AmountRequired) için HTTP eşlemesi Faz 2 API'de; GitHub Actions faturalandırma

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
