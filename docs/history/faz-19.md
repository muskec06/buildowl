# Faz 19 — devir notu arşivi

### 01-kullanicilar-projeler — tamam (ce1bb37)
- Ne var: `core/accounts.py`, `core/projects.py`, `/api/v1/admin/users|roles|projects`; web `app/admin` (`AdminLayout`, `Users`, `UserDialog`, `Projects`)
- Sonraki adımın kullanacağı: yeni yönetim bölümü `ADMIN_SECTIONS`'a eklenir; `useProject().canOrg` kuruluş düzeyindeki izin
- Çalıştır: bash scripts/e2e.sh apps/web/e2e/admin.e2e.mjs
- Karar: D-155, D-156
- Açık/sorun: yöneticinin verdiği parola ilk girişte değiştirilmiyor (02)

