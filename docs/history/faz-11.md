# Faz 11 — devir notu arşivi

### 01b-modul-araclari — tamam (84b264b)
- Ne var: araçlar `finance.cash_flow`, `procurement.open_orders`, `cost.project_cost`, `site.progress` (api.py `*_tool`, uç fonksiyonunu çağırır), `schedule.delays` (schedule/delays.py `find_delays`, `project_delays`); `AssistantTool.web_path` (describe_tools'ta); açıklamalar modül i18n + web i18n
- Sonraki adımın kullanacağı: `service.available_tools` (name, description_key, input/output_schema, web_path), `service.run_tool`; `core.i18n.translate(description_key, locale)` model için araç açıklaması
- Çalıştır: uv run pytest -q tests/integration/test_module_tools.py buildowl/modules/schedule/tests/test_delays.py
- Karar: D-133
- Açık/sorun: kayıt düzeyinde bağlantı (sipariş/hakediş) için belge türü `web_path` kullanılabilir (02'de)

### 01a-arac-katmani-cekirdek — tamam (0d2b7df)
- Ne var: modül `assistant` (manifest: izin `assistant.use`, tablo yok); service.py (`load_settings`/`Settings`, `masker_for`/`Masker.mask|unmask`, `shrink`, `available_tools`, `run_tool` → `ToolResult(name, data, truncated)`, `allowed`); testler modülde + tests/integration/test_assistant_tools.py
- Sonraki adımın kullanacağı: manifest `assistant_tools` deseni (contract `summary.py`); `run_tool(session, ctx, name, args, settings=, masker=)`
- Çalıştır: uv run pytest -q buildowl/modules/assistant tests/integration/test_assistant_tools.py
- Karar: D-132; adım bölündü (01b modül araçları)
- Açık/sorun: maskeleme firma adını metin içinde de değiştirir (≥3 karakter); proje/kişi adları maskelenmez
