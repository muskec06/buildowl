# Faz 21 — devir notu arşivi

## Faz 21 — Pilot öncesi eksikler (kullanıcı isteği 2026-12-23)

| Adım | Durum |
| --- | --- |
| 01-hatirlatmalar | tamam |
| 02-butce-uyarisi | tamam |
| 03-onay-vekaleti | tamam |
| 04-arama-ve-projeler | tamam |
| 05-denetim-ve-kurtarma | tamam |

### 05-denetim-ve-kurtarma — tamam (8721e79)
- Ne var: `core/audit_log.py` (`entries`, `audit_xlsx`), `/admin/audit`, `/audit/types`, `/audit.xlsx`, web `/admin/audit`; `core/auth/second_factor.py` (`verify`, `new_codes`, `turn_off`), göç 0034 (`core_recovery_code`, denetim dizinleri); `scripts/audit_packages.py` + `accepted_vulnerabilities.toml`, `packages` iş akışı
- Sonraki adımın kullanacağı: yeni tablo eklenince `audit.entity.<tablo>` metni sunucu ve web kataloglarına (test denetler); bir kez gösterilen pencere için `Dialog dismissible={false}`
- Çalıştır: uv run python scripts/audit_packages.py
- Karar: D-174, D-175, D-176
- Açık/sorun: pillow istisnası 2027-03-31'de yeniden bakılacak; Excel en yeni 20.000 kaydı alır

### 04-arama-ve-projeler — tamam (4a73c7e)
- Ne var: `core/search.py` (`search`, `Hit`, `fold`, `matches`, `readable`), `core/overview.py` (`Metric`, `money`), `/shell/search`, `/shell/projects/{id}/overview`; sağlayıcılar contract, finance, supplier, cost, schedule; web `CommandPalette` + `app/projects/ProjectsOverview.tsx`
- Sonraki adımın kullanacağı: yok
- Çalıştır: uv run pytest -q tests/db/test_search.py tests/integration/test_projects_overview.py
- Karar: D-173
- Açık/sorun: yok

### 03-onay-vekaleti — tamam (e743e5f)
- Ne var: `core/delegations.py` (`create`, `end`, `delegators`, `deputies`), göç 0033 (`core_approval_delegation`, `core_approval_step.on_behalf_of`), `approvals.principals/decider`, `/approvals/delegations`, `/approvals/people`; web `/approvals/deputies`; bildirim `approval.delegated`
- Sonraki adımın kullanacağı: `approvals.pending_for_user` artık üçlü döner (belge, adım, kimin adına)
- Çalıştır: bash scripts/e2e.sh apps/web/e2e/deputies.e2e.mjs
- Karar: D-172
- Açık/sorun: `/approvals/people` açık hesapların adını kuruluştaki herkese gösterir (vekil seçmek için)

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

