# Faz 13 / 01 — Tutarlılık düzeltmeleri

**Oku:** `core/api/deps.py`, `core/documents.py`, `core/backup.py`, `core/audit.py`, `core/push.py`.

**Amaç:** 2026-12-22 gözden geçirmesinde deneyle doğrulanan hatalar pilot öncesi kapansın.

**Yapılacaklar**
- Commit yanıttan ve arka plan işlerinden önce: başarısız commit 5xx döner, dosya baytı silinmez.
- Belge durum geçişi, düzenleme ve onaya gönderme belge satırını kilitler, güncel hali okur.
- Yedek tek anlık görüntüden alınır; başarısız yedek bir saat sonra yeniden denenir.
- Toplu silmeler denetim kaydına girer; cihaz kaydında kullanıcı yazılır, belirteç gizlenir.
- `upgrade.sh` yedek ve göç sırasında `ops` servisini de durdurur.
- Testler gerçek (commit edilen) işlemlerle: `tests/db/test_consistency.py`.

**Bitti sayılır:** pytest, ruff, pyright, e2e temiz; CI sonucu GitHub'da görülmüş.

**Kapsam dışı:** 02'deki konular.
