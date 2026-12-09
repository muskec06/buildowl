# Faz 2 — Contract API: arşiv

## Adım tablosu (faz sonu)

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-sozlesme | steps/faz-2/01-sozlesme.md | tamam |
| 02-hakedis | steps/faz-2/02-hakedis.md | tamam |
| 03-ozet | steps/faz-2/03-ozet.md | tamam |

## Devir notları

### 01-sozlesme — tamam (58a8203)
- Ne var: core/api/common.py (`install_errors`, `ERRORS`, `ApiError`, `Page`, `encode_cursor/decode_cursor`, `IdempotencyDep`, `module_gate`), core/api/documents.py (`DocumentOut`, `document_out`, onay/ret/iptal/yorum/geçmiş, `/approvals/pending`), `Manifest.router`; contract api.py + service (`list_contracts`, `get_contract`, `update_contract`, `correct_contract`); göç 0009
- Sonraki adımın kullanacağı: hakediş uçları aynı kalıp (api.py `_out`, `idem.remember`); test fikstürleri `api`, `login` (tests/db/fixtures.py), `actors`
- Çalıştır: uv run pytest -q buildowl/modules/contract/tests/test_api.py
- Karar: D-075..D-078
- Açık/sorun: hakedişi olan sözleşmenin iptali engellenmiyor (ortak iptal ucu) → 02'de kural; GitHub Actions faturalandırma

### 02-hakedis — tamam (bd41612)
- Ne var: contract service (`preview_claim`, `update_claim`, `correct_claim`, `get_claim`, `list_claims_page`, `claim_warnings`, `_live_claims`, veto `on_contract_cancelled`), schemas (`ClaimUpdate`, `ClaimFilter`, `ClaimOut`, `ClaimCalcOut`, `ClaimWarning`), api `/contract/claims`, `/contracts/{id}/claims[/preview]`; core `Conflict`
- Sonraki adımın kullanacağı: toplamlar `_live_claims` + `summarize_contract`; uyarılar `_claim_warnings`; `api` fikstürü istek başına savepoint (hata o isteği geri alır)
- Çalıştır: uv run pytest -q buildowl/modules/contract/tests/test_claim_api.py
- Karar: D-079..D-081
- Açık/sorun: xlsx doğrulaması `list_claims` (iptaller dahil) kullanıyor — içe aktarmada iptal yok; GitHub Actions faturalandırma
