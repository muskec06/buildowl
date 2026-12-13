# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-11/04b-faz-kapanisi (HATIRLAT: gerçek kimlik sağlayıcı seçimi ve kaydı, SMTP sunucusu ve gönderen adresi — şimdilik sahte sağlayıcı/sunucu; pilot sunucu/alan adı, onay limitleri, uzak yedek hedefi; vitrin onayı D-085; Claude API anahtarı ortam değişkeni (BUILDOWL_ANTHROPIC_API_KEY/_MODEL) + api.anthropic.com ağ izni; Claude API aylık harcama sınırı (kullanıcı isteği: en son hatırlat))
**Rapor sayacı:** 3/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-13-faz-11-ara.md
**Tamamlanan fazlar:** Faz 0, Faz 1, Faz 2, Faz 3, Faz 4 (2026-12-09), Faz 5 (2026-12-11), Faz 6 (2026-12-11), Faz 7 (2026-12-11), Faz 8 (2026-12-12), Faz 9 (2026-12-12), Faz 10 (2026-12-13)

## Fazlar

| Faz | Ad | Adım | Durum |
| --- | --- | --- | --- |
| 0 | Temel | 6 | tamam |
| 1 | Platform | 5 | tamam |
| 2 | Contract API | 3 | tamam |
| 3 | Web temel | 11 | tamam |
| 4 | Pilot kurulum | 3 | tamam |
| 5 | Finance | 6 | tamam |
| 6 | Procurement + Supplier | 9 | tamam |
| 7 | Cost | 5 | tamam |
| 8 | Site + mobil | 5 | tamam |
| 9 | Schedule + Contract+ | 9 | tamam |
| 10 | Ops+ | 5 | tamam |
| 11 | Assistant | 8 | aktif |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 11 — Assistant

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01a-arac-katmani-cekirdek | steps/faz-11/01a-arac-katmani-cekirdek.md | tamam |
| 01b-modul-araclari | steps/faz-11/01b-modul-araclari.md | tamam |
| 02a-saglayici-ve-sohbet-servisi | steps/faz-11/02a-saglayici-ve-sohbet-servisi.md | tamam |
| 02b-sohbet-paneli | steps/faz-11/02b-sohbet-paneli.md | tamam |
| 03a-hakedis-aciklamasi-ve-ekran-yardimi | steps/faz-11/03a-hakedis-aciklamasi-ve-ekran-yardimi.md | tamam |
| 03b-rapor-taslagi | steps/faz-11/03b-rapor-taslagi.md | tamam |
| 04a-degerlendirme-seti | steps/faz-11/04a-degerlendirme-seti.md | tamam |
| 04b-faz-kapanisi | steps/faz-11/04b-faz-kapanisi.md | bekliyor |

## Devir notları (son 3)

### 04a-degerlendirme-seti — tamam (986f999)
- Ne var: evals/assistant/cases.toml (38 soru); buildowl/assistant_eval.py (`build` → `EvalData(ctx, project_id, refs)`, örnek veri); assistant/evaluation.py (`load_cases`, `run`, `OracleProvider`, `summary`, `table`); CLI `assistant-eval`; CI adımı; `chat.readings` dışa açıldı
- Sonraki adımın kullanacağı: `uv run buildowl assistant-eval --provider claude --limit 5` (anahtar varsa, ücretli)
- Çalıştır: uv run buildowl assistant-eval
- Karar: D-138; adım bölündü (04b faz kapanışı)
- Açık/sorun: gerçek modelle ölçüm anahtar bekliyor; kahin sağlayıcı model kalitesini değil veri/araç doğruluğunu ölçer

### 03b-rapor-taslagi — tamam (7eeceeb)
- Ne var: assistant/report.py (`draft_report`, `SECTIONS`, `money_text`); api `POST /api/v1/assistant/report` (422 `invalid_period`); `chat.count`; web app/assistant/ReportDraft.tsx (`/assistant/report`; kopyala, Word .doc, `fileName`), panel `app/assistant/`'e taşındı; hooks `useAssistantReport`; e2e rapor akışı
- Sonraki adımın kullanacağı: `chat.ask(...)`, `report.draft_report(session, ctx, project_id, from, to, locale=, provider=, summary=)`, `providers.FakeProvider(turns=...)`, `chat.unverified`
- Çalıştır: uv run pytest -q tests/integration/test_assistant_report.py
- Karar: D-137
- Açık/sorun: model özeti gerçek API ile denenmedi (anahtar ortamda yok); taslak kaydedilmez

### 03a-hakedis-aciklamasi-ve-ekran-yardimi — tamam (291d820)
- Ne var: calc/claim.py (`explain_claim`, `explained_total`, `ExplainLine`); contract/explain.py (araçlar `contract.claims`, `contract.claim_explain`); assistant/screens.py (`assistant.screens`); menü etiketleri modül i18n'inde; altın test `test_v2_claim_explanations_add_up`
- Sonraki adımın kullanacağı: araçlar `contract.monthly_flow`, `finance.cash_flow`, `cost.project_cost`, `site.progress`, `schedule.delays`; `chat.unverified(text, outputs)`; `providers.FakeProvider(turns=...)`
- Çalıştır: uv run pytest -q tests/integration/test_assistant_explain.py tests/golden
- Karar: D-136; adım bölündü (03b rapor taslağı)
- Açık/sorun: oran sonradan değiştiyse satır "elle girilmiş" görünür (kayıtlı tutar esas)

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
