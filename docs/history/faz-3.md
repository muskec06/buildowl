

### 03b-form-belge-basligi — tamam (ed9ff05)
- Ne var: app/form `useForm(schema, initial, {readOnly, codeFields})` (`validate`, `applyError`, `writeKey`, `succeeded`); design `MoneyInput`, `DateInput`, `DocumentHeaderView`, format `parseDecimalInput`/`parseDateInput`; app/document `DocumentHeader` (+`ModuleActions`); `ApiError.fields`; çekirdek `documents.allowed_actions`, `approvals.can_decide`, `DocumentOut.actions`
- Sonraki adımın kullanacağı: `<DocumentHeader document={doc} onEdit onSubmit={key => call(api.POST(.../submit, {headers:{"Idempotency-Key":key}}))} onCorrect/>`; form alanı `form.set(name, value, valid)`, hata `tx(form.errors[name])`
- Çalıştır: cd apps/web && pnpm test
- Karar: D-091, D-092
- Açık/sorun: vitrin (form + belge başlığı eklendi) kullanıcı onayı bekliyor
