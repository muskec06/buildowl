# Faz 21 — devir notu arşivi

### 02-butce-uyarisi — tamam (466324d)
- Ne var: `calc/cost.mismatches` (saf, tutar değiştirmez), `ProjectCostOut.mismatches`, `GET /cost/budgets/{id}/mismatches` (taslak bütçe onaylanmış gibi), web `cost/Mismatches.tsx` (maliyet ekranı ve bütçe belgesi)
- Sonraki adımın kullanacağı: —
- Çalıştır: uv run pytest -q tests/calc/test_cost.py tests/integration/test_cost_summary.py
- Karar: D-171
- Açık/sorun: Excel maliyet raporunda uyarı yok; kendi bütçesi olan gider türünde uyarı çıkmaz (gerçek aşım sayılır)

### 01-hatirlatmalar — tamam (35128c5)
- Ne var: `core/reminders.py` (`Due`, `lead_days`, `run`), göç 0032 (`core_reminder`), `buildowl remind [--any-hour]`, `ops` servisi saatte bir çalıştırır; sağlayıcılar: `finance/cheques.due`, `contract/reminders.due`, `supplier/reminders.due`, `procurement/service.due`
- Sonraki adımın kullanacağı: yeni tarih için `Provider("core.due", ...)` (docs/MODULE_GUIDE.md 4e)
- Çalıştır: uv run pytest -q tests/db/test_reminders.py
- Karar: D-170
- Açık/sorun: ilk çalıştırma geçmişte kalmış bütün tarihleri tek bildirimde toplar; hatırlatma yazma izni olana gider

