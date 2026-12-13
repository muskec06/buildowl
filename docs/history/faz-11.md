# Faz 11 — devir notu arşivi

### 01a-arac-katmani-cekirdek — tamam (0d2b7df)
- Ne var: modül `assistant` (manifest: izin `assistant.use`, tablo yok); service.py (`load_settings`/`Settings`, `masker_for`/`Masker.mask|unmask`, `shrink`, `available_tools`, `run_tool` → `ToolResult(name, data, truncated)`, `allowed`); testler modülde + tests/integration/test_assistant_tools.py
- Sonraki adımın kullanacağı: manifest `assistant_tools` deseni (contract `summary.py`); `run_tool(session, ctx, name, args, settings=, masker=)`
- Çalıştır: uv run pytest -q buildowl/modules/assistant tests/integration/test_assistant_tools.py
- Karar: D-132; adım bölündü (01b modül araçları)
- Açık/sorun: maskeleme firma adını metin içinde de değiştirir (≥3 karakter); proje/kişi adları maskelenmez
