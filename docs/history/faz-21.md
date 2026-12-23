# Faz 21 — devir notu arşivi

### 01-hatirlatmalar — tamam (35128c5)
- Ne var: `core/reminders.py` (`Due`, `lead_days`, `run`), göç 0032 (`core_reminder`), `buildowl remind [--any-hour]`, `ops` servisi saatte bir çalıştırır; sağlayıcılar: `finance/cheques.due`, `contract/reminders.due`, `supplier/reminders.due`, `procurement/service.due`
- Sonraki adımın kullanacağı: yeni tarih için `Provider("core.due", ...)` (docs/MODULE_GUIDE.md 4e)
- Çalıştır: uv run pytest -q tests/db/test_reminders.py
- Karar: D-170
- Açık/sorun: ilk çalıştırma geçmişte kalmış bütün tarihleri tek bildirimde toplar; hatırlatma yazma izni olana gider

