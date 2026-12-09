

### 03-ozet — tamam (c6b162e)
- Ne var: modules/contract/summary.py (`project_summary`, `monthly_flow`, `warnings`, `SummaryQuery`, `ProjectSummaryOut`...), calc `total_summaries`/`SummaryTotals`, core/tools.py (`describe_tools`, `call_tool`), `AssistantTool.input_model/output_model`; uçlar `/contract/summary`, `/summary/monthly`, `/warnings`; Faz 3 adım dosyaları, Faz 2 raporu
- Sonraki adımın kullanacağı: web istemcisi OpenAPI'den (`/openapi.json`); hata kodları `core/api/common.ERRORS` + `Conflict.code`; tutar alanları maskeliyse `null`
- Çalıştır: uv run pytest -q buildowl/modules/contract/tests/test_summary.py
- Karar: D-082..D-083
- Açık/sorun: ödemeler Faz 5'te (kalan borç = ödenecek); GitHub Actions faturalandırma
