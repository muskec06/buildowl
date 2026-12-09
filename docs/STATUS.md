# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-3/01-tasarim-sistemi
**Rapor sayacı:** 0/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-09-faz-2-faz-sonu.md
**Tamamlanan fazlar:** Faz 0, Faz 1, Faz 2 (2026-12-09)

## Fazlar

| Faz | Ad | Adım | Durum |
| --- | --- | --- | --- |
| 0 | Temel | 6 | tamam |
| 1 | Platform | 5 | tamam |
| 2 | Contract API | 3 | tamam |
| 3 | Web temel | 7 | aktif |
| 4 | Pilot kurulum | 3 | bekliyor |
| 5 | Finance | 4 | bekliyor |
| 6 | Procurement + Supplier | 5 | bekliyor |
| 7 | Cost | 4 | bekliyor |
| 8 | Site + mobil | 5 | bekliyor |
| 9 | Schedule + Contract+ | 5 | bekliyor |
| 10 | Ops+ | 3 | bekliyor |
| 11 | Assistant | 4 | bekliyor |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 3 — Web temel

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-tasarim-sistemi | steps/faz-3/01-tasarim-sistemi.md | bekliyor |
| 02-kabuk | steps/faz-3/02-kabuk.md | bekliyor |
| 03-liste-form-altyapisi | steps/faz-3/03-liste-form-altyapisi.md | bekliyor |
| 04-sozlesmeler | steps/faz-3/04-sozlesmeler.md | bekliyor |
| 05-hakedis | steps/faz-3/05-hakedis.md | bekliyor |
| 06-ozet-panosu | steps/faz-3/06-ozet-panosu.md | bekliyor |
| 07-excel-disa-aktarma | steps/faz-3/07-excel-disa-aktarma.md | bekliyor |

## Devir notları (son 3)

### 03-ozet — tamam (c6b162e)
- Ne var: modules/contract/summary.py (`project_summary`, `monthly_flow`, `warnings`, `SummaryQuery`, `ProjectSummaryOut`...), calc `total_summaries`/`SummaryTotals`, core/tools.py (`describe_tools`, `call_tool`), `AssistantTool.input_model/output_model`; uçlar `/contract/summary`, `/summary/monthly`, `/warnings`; Faz 3 adım dosyaları, Faz 2 raporu
- Sonraki adımın kullanacağı: web istemcisi OpenAPI'den (`/openapi.json`); hata kodları `core/api/common.ERRORS` + `Conflict.code`; tutar alanları maskeliyse `null`
- Çalıştır: uv run pytest -q buildowl/modules/contract/tests/test_summary.py
- Karar: D-082..D-083
- Açık/sorun: ödemeler Faz 5'te (kalan borç = ödenecek); GitHub Actions faturalandırma

### 02-hakedis — tamam (bd41612)
- Ne var: contract service (`preview_claim`, `update_claim`, `correct_claim`, `get_claim`, `list_claims_page`, `claim_warnings`, `_live_claims`, veto `on_contract_cancelled`), schemas (`ClaimUpdate`, `ClaimFilter`, `ClaimOut`, `ClaimCalcOut`, `ClaimWarning`), api `/contract/claims`, `/contracts/{id}/claims[/preview]`; core `Conflict`
- Sonraki adımın kullanacağı: toplamlar `_live_claims` + `summarize_contract`; uyarılar `_claim_warnings`; `api` fikstürü istek başına savepoint (hata o isteği geri alır)
- Çalıştır: uv run pytest -q buildowl/modules/contract/tests/test_claim_api.py
- Karar: D-079..D-081
- Açık/sorun: xlsx doğrulaması `list_claims` (iptaller dahil) kullanıyor — içe aktarmada iptal yok; GitHub Actions faturalandırma

### 01-sozlesme — tamam (58a8203)
- Ne var: core/api/common.py (`install_errors`, `ERRORS`, `ApiError`, `Page`, `encode_cursor/decode_cursor`, `IdempotencyDep`, `module_gate`), core/api/documents.py (`DocumentOut`, `document_out`, onay/ret/iptal/yorum/geçmiş, `/approvals/pending`), `Manifest.router`; contract api.py + service (`list_contracts`, `get_contract`, `update_contract`, `correct_contract`); göç 0009
- Sonraki adımın kullanacağı: hakediş uçları aynı kalıp (api.py `_out`, `idem.remember`); test fikstürleri `api`, `login` (tests/db/fixtures.py), `actors`
- Çalıştır: uv run pytest -q buildowl/modules/contract/tests/test_api.py
- Karar: D-075..D-078
- Açık/sorun: hakedişi olan sözleşmenin iptali engellenmiyor (ortak iptal ucu) → 02'de kural; GitHub Actions faturalandırma

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
