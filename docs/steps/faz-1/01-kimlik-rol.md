# Faz 1 / 01 — Kimlik ve rol

**Oku:** PROJECT.md bölüm 7 (Yetkilendirme, Kimlik ve SSO); D-007, D-016.

**Amaç:** Kullanıcı giriş yapar; her servis çağrısı izin + proje kapsamı ile tek yerde denetlenir.

**Yapılacaklar**
- `core/auth`: `AuthProvider` arayüzü + yerel sağlayıcı (argon2 parola, JWT çerez, TOTP kaydı/doğrulama).
- Roller (`viewer`, `editor`, `approver`, `finance`, `purchasing`, `site`, `admin`) = izin kümesi;
  izin adları manifestten (`<modül>.<nesne>.<eylem>`); `project_members` ile proje kapsamı.
- `core/permissions.py`: `require(ctx, permission, project_id=None)` — servis katmanındaki tek denetim;
  org kapsamı (org_id) her sorguda zorunlu.
- Alan düzeyi: tutar alanları `cost.read` yoksa maskelenir.
- FastAPI uygulama iskeleti (`buildowl api`), `/api/v1/auth/*` uçları, oturum bağımlılığı.
- Testler: giriş, TOTP, yanlış proje kapsamı reddi, başka org verisine erişim reddi, maskeleme.

**Bitti sayılır:** test + ruff + pyright yeşil; denetim kaydı giriş olaylarını tutar; push.

**Kapsam dışı:** OIDC/SSO (Faz 10), kullanıcı yönetimi ekranları (Faz 3), parola sıfırlama e-postası.
