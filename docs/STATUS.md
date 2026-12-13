# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-11/02b-sohbet-paneli (HATIRLAT: gerçek kimlik sağlayıcı seçimi ve kaydı, SMTP sunucusu ve gönderen adresi — şimdilik sahte sağlayıcı/sunucu; pilot sunucu/alan adı, onay limitleri, uzak yedek hedefi; vitrin onayı D-085; Faz 11/02 için Claude API hesabı ve aylık harcama sınırı)
**Rapor sayacı:** 3/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-13-faz-10-faz-sonu.md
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
| 11 | Assistant | 6 | aktif |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 11 — Assistant

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01a-arac-katmani-cekirdek | steps/faz-11/01a-arac-katmani-cekirdek.md | tamam |
| 01b-modul-araclari | steps/faz-11/01b-modul-araclari.md | tamam |
| 02a-saglayici-ve-sohbet-servisi | steps/faz-11/02a-saglayici-ve-sohbet-servisi.md | tamam |
| 02b-sohbet-paneli | steps/faz-11/02b-sohbet-paneli.md | bekliyor |
| 03-aciklama-ve-rapor | steps/faz-11/03-aciklama-ve-rapor.md | bekliyor |
| 04-degerlendirme-seti | steps/faz-11/04-degerlendirme-seti.md | bekliyor |

## Devir notları (son 3)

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

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
