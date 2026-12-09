# Faz 1 — Platform: arşivlenmiş devir notları

### 01-kimlik-rol — tamam (339d3e9)
- Ne var: core/auth/ (passwords, totp, tokens, provider: `LocalAuthProvider`, `AuthProvider`), core/permissions.py (`load_context`, `mask_amounts`, `AMOUNT`, `CORE_PERMISSIONS`), core/api/ (deps: `SessionDep`, `UserDep`, `ContextDep`; auth router), buildowl/app.py (`create_app`), core/users.py (`create_user`); göç 0004
- Sonraki adımın kullanacağı: servislerde `require(ctx, ...)`; HTTP'de `ContextDep`; tutar alanları `Annotated[Decimal | None, AMOUNT]` + `mask_amounts`; açık denetim için `record_event`
- Çalıştır: BUILDOWL_COOKIE_SECURE=0 uv run buildowl api (önce create-user)
- Karar: D-047..D-052
- Açık/sorun: modül API yönlendirmesi manifestten yok (Faz 2); TOTP sırrı şifresiz (D-052); GitHub Actions faturalandırma
