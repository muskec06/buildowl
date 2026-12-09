

### 03a-liste-altyapisi — tamam (0476c9e)
- Ne var: design `DataTable` (+`TableViewState`, `emptyViewState`; meta `label/numeric/decimal`), format `compareDecimal`; app/list `useCursorList`, `useSavedViews`, `SavedViewPicker`; çekirdek `core/views.py` + `/api/v1/views` (göç 0010); vitrinde örnek veri tablosu; adım 03 → 03a/03b bölündü
- Sonraki adımın kullanacağı: `useCursorList(key, cursor => call(api.GET(..., {query:{cursor}})))` + `useSavedViews("<modül>.<liste>")` → `<DataTable state=... toolbar={<SavedViewPicker/>}>`
- Çalıştır: cd apps/web && pnpm test ; uv run pytest -q tests/db/test_views_api.py
- Karar: D-089, D-090
- Açık/sorun: vitrin kullanıcı onayı

### 02-kabuk — tamam (2f3de25)
- Ne var: apps/web src/api (`api`, `call`, `ApiError`, `idempotencyKey`, hooks `useMe/useShell/useLogin/useLogout/useUnreadCount/useNotifications`), src/app (`App`, `createQueryClient`, `Layout`, `Login` TOTP'li, `CommandPalette` Ctrl+K, `NotificationBell`, `ContextPanel`, `ProjectProvider/useProject`), `Popover`; PWA (public/manifest, sw.js); çekirdek `GET /api/v1/shell`, CLI `buildowl openapi`
- Sonraki adımın kullanacağı: `call(api.GET(...))` + TanStack Query; seçili proje `useProject().current`; rota ekleme `app/App.tsx` `routes()`; hata metni `tx(\`error.${code}\`)`
- Çalıştır: cd apps/web && pnpm test ; bash scripts/e2e.sh (Playwright, yerel)
- Karar: D-086..D-088
- Açık/sorun: e2e CI'da değil (PostgreSQL gerekir); vitrin kullanıcı onayı
