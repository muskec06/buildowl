# Faz 11 — devir notu arşivi

### 02b-sohbet-paneli — tamam (3de6586)
- Ne var: app/AssistantPanel.tsx (sağ panel; kaynak ekran bağlantısı, `unverified` uyarısı, kullanım), Layout başlık düğmesi + komut; hooks `useAssistantUsage`, `useAssistantChat`; e2e/assistant.e2e.mjs (e2e.sh: `assistant.enabled`=1, sahte sağlayıcı); tests/test_live.py (`-m live`); KURULUM "Yapay zekâ asistanı", compose/.env.example anahtar ve model
- Sonraki adımın kullanacağı: `chat.ask(session, ctx, question, provider=, locale=, project_id=, history=)`; `providers.get_provider()`; panel `AssistantPanel`
- Çalıştır: bash scripts/e2e.sh (asistan: apps/web/e2e/assistant.e2e.mjs)
- Karar: D-135; ara rapor docs/reports/2026-12-13-faz-11-ara.md
- Açık/sorun: gerçek API denemesi anahtar ortama eklenince (`uv run pytest -q -m live`); kurum parametreleri için ekran/komut yok (SQL)

### 02a-saglayici-ve-sohbet-servisi — tamam (af00d4f)
- Ne var: assistant/providers.py (`LLMProvider`, `FakeProvider` (varsayılan: ilk araç + tutarlar), `ClaudeProvider` (SDK, araç adı `.`→`__`, bloklar aynen geri), `get_provider`/`set_provider`); chat.py (`ask`, `usage`, `unverified`, `AssistantOff`, `LimitReached`); tablo `assistant_usage` (göç 0028); api.py `POST /api/v1/assistant/chat`, `GET /api/v1/assistant/usage`
- Sonraki adımın kullanacağı: `ChatIn{question, project_id?, history[]}` → `ChatOut{answer, tools[{name, web_path}], unverified[], truncated[], stopped, usage}`; `UsageOut{enabled, available, ...}`; hata kodları `assistant_off|assistant_limit_user|assistant_limit_org|assistant_provider`
- Çalıştır: uv run pytest -q tests/integration/test_assistant_chat.py buildowl/modules/assistant
- Karar: D-134 (D-132'nin "tablo yok" kısmı değişti); adım bölündü (02b web paneli + KURULUM)
- Açık/sorun: gerçek Claude hesabı/anahtarı ve aylık limit bekleniyor; model adı ortamdan (`BUILDOWL_ANTHROPIC_MODEL`)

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
