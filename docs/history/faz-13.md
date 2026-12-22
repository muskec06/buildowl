# Faz 13 — devir notu arşivi

| Adım | Durum |
| --- | --- |
| 01-tutarlilik | tamam |
| 02-kalan-yarislar | tamam |

### 02-kalan-yarislar — tamam (92bb71f)
- Ne var: core/documents.py `lock_entities`; contract/finance/procurement üst belge kilitleri; calc/closeout.py `retention_balance` (hiç çalışmayan teminat vetosu düzeldi); Caddyfile CSP + vite preview aynı politika; e2e/csp-guard.mjs; `POST /notifications/devices/remove`; CI'da web imajı denemesi; tests/integration/test_races.py (`World.race`); `committed_url` fikstürü
- Sonraki adımın kullanacağı: başka belgeye bağlı kural yazan her servis önce `lock_document` / `lock_entities` çağırır (sıra: ödeme → hakediş → sözleşme)
- Çalıştır: uv run pytest -q tests/integration/test_races.py
- Karar: D-143
- Açık/sorun: CSP Capacitor kabuğunda ve S3 yönlendirmesinde denenmedi (cihaz ve S3 yok)

### 01-tutarlilik — tamam (ba7f383)
- Ne var: core/api/deps.py (`SessionDep` scope=function: commit yanıttan önce); core/documents.py (`lock`, `lock_document`); core/audit.py (`delete_rows`); core/backup.py (`_dump`: tek anlık görüntü); core/push.py denetim ve `prune`; compose yedek yeniden denemesi; upgrade.sh `ops`; tests/db/test_consistency.py
- Sonraki adımın kullanacağı: `documents.lock_document(session, ctx, DOC, gövde)`; `audit.delete_rows(session, select(...))`; `world` fikstürü (commit edilen veritabanı)
- Çalıştır: uv run pytest -q tests/db/test_consistency.py
- Karar: D-142
- Açık/sorun: üst belge ↔ bağlı kayıt yarışları ve CSP 02'de; GitHub CI 2026-12-22'ye dek ödeme sorunu yüzünden hiç çalışmamıştı (87 çalıştırma); pnpm sürümü, PostgreSQL 16 istemcisi ve e2e adresi düzeltildi, ilk yeşil çalıştırma 51016679828. Her push sonrası CI sonucuna bakılır; repo private olunca ödeme sorunu çözülmezse CI yine durur
