# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-3/04-sozlesmeler (vitrin onayı bekleniyor, D-085)
**Rapor sayacı:** 0/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-09-faz-3-ara.md
**Tamamlanan fazlar:** Faz 0, Faz 1, Faz 2 (2026-12-09)

## Fazlar

| Faz | Ad | Adım | Durum |
| --- | --- | --- | --- |
| 0 | Temel | 6 | tamam |
| 1 | Platform | 5 | tamam |
| 2 | Contract API | 3 | tamam |
| 3 | Web temel | 7 | aktif |
| 4 | Pilot kurulum | 3 | bekliyor |
| 5 | Finance | 4 | bekliyor |
| 6 | Procurement + Supplier | 5 | bekliyor |
| 7 | Cost | 4 | bekliyor |
| 8 | Site + mobil | 5 | bekliyor |
| 9 | Schedule + Contract+ | 5 | bekliyor |
| 10 | Ops+ | 3 | bekliyor |
| 11 | Assistant | 4 | bekliyor |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 3 — Web temel

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-tasarim-sistemi | steps/faz-3/01-tasarim-sistemi.md | tamam (onay bekliyor) |
| 02-kabuk | steps/faz-3/02-kabuk.md | tamam |
| 03a-liste-altyapisi | steps/faz-3/03a-liste-altyapisi.md | tamam |
| 03b-form-belge-basligi | steps/faz-3/03b-form-belge-basligi.md | tamam |
| 04-sozlesmeler | steps/faz-3/04-sozlesmeler.md | bekliyor |
| 05-hakedis | steps/faz-3/05-hakedis.md | bekliyor |
| 06-ozet-panosu | steps/faz-3/06-ozet-panosu.md | bekliyor |
| 07-excel-disa-aktarma | steps/faz-3/07-excel-disa-aktarma.md | bekliyor |

## Devir notları (son 3)

### 03b-form-belge-basligi — tamam (ed9ff05)
- Ne var: app/form `useForm(schema, initial, {readOnly, codeFields})` (`validate`, `applyError`, `writeKey`, `succeeded`); design `MoneyInput`, `DateInput`, `DocumentHeaderView`, format `parseDecimalInput`/`parseDateInput`; app/document `DocumentHeader` (+`ModuleActions`); `ApiError.fields`; çekirdek `documents.allowed_actions`, `approvals.can_decide`, `DocumentOut.actions`
- Sonraki adımın kullanacağı: `<DocumentHeader document={doc} onEdit onSubmit={key => call(api.POST(.../submit, {headers:{"Idempotency-Key":key}}))} onCorrect/>`; form alanı `form.set(name, value, valid)`, hata `tx(form.errors[name])`
- Çalıştır: cd apps/web && pnpm test
- Karar: D-091, D-092
- Açık/sorun: vitrin (form + belge başlığı eklendi) kullanıcı onayı bekliyor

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

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
