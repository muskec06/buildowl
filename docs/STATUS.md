# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-11/03b-rapor-taslagi (HATIRLAT: gerçek kimlik sağlayıcı seçimi ve kaydı, SMTP sunucusu ve gönderen adresi — şimdilik sahte sağlayıcı/sunucu; pilot sunucu/alan adı, onay limitleri, uzak yedek hedefi; vitrin onayı D-085; Claude API anahtarı ortam değişkeni (BUILDOWL_ANTHROPIC_API_KEY/_MODEL) + api.anthropic.com ağ izni; Claude API aylık harcama sınırı (kullanıcı isteği: en son hatırlat))
**Rapor sayacı:** 1/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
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
| 11 | Assistant | 7 | aktif |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 11 — Assistant

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01a-arac-katmani-cekirdek | steps/faz-11/01a-arac-katmani-cekirdek.md | tamam |
| 01b-modul-araclari | steps/faz-11/01b-modul-araclari.md | tamam |
| 02a-saglayici-ve-sohbet-servisi | steps/faz-11/02a-saglayici-ve-sohbet-servisi.md | tamam |
| 02b-sohbet-paneli | steps/faz-11/02b-sohbet-paneli.md | tamam |
| 03a-hakedis-aciklamasi-ve-ekran-yardimi | steps/faz-11/03a-hakedis-aciklamasi-ve-ekran-yardimi.md | tamam |
| 03b-rapor-taslagi | steps/faz-11/03b-rapor-taslagi.md | bekliyor |
| 04-degerlendirme-seti | steps/faz-11/04-degerlendirme-seti.md | bekliyor |

## Devir notları (son 3)

### 03a-hakedis-aciklamasi-ve-ekran-yardimi — tamam (291d820)
- Ne var: calc/claim.py (`explain_claim`, `explained_total`, `ExplainLine`); contract/explain.py (araçlar `contract.claims`, `contract.claim_explain`); assistant/screens.py (`assistant.screens`); menü etiketleri modül i18n'inde; altın test `test_v2_claim_explanations_add_up`
- Sonraki adımın kullanacağı: araçlar `contract.monthly_flow`, `finance.cash_flow`, `cost.project_cost`, `site.progress`, `schedule.delays`; `chat.unverified(text, outputs)`; `providers.FakeProvider(turns=...)`
- Çalıştır: uv run pytest -q tests/integration/test_assistant_explain.py tests/golden
- Karar: D-136; adım bölündü (03b rapor taslağı)
- Açık/sorun: oran sonradan değiştiyse satır "elle girilmiş" görünür (kayıtlı tutar esas)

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

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
