

### 04b-sozlesme-formu — tamam (3a9d4e6)
- Ne var: modules/contract/ContractForm (`mode` create/edit/correct; `fromContract`, `toBody`, `changed`), rotalar `/contract/new`, `/:id/edit`, `/:id/correct`; `DocumentHeader.onCorrectPage` + görünümde `direct`; format `shiftDecimal`; `MoneyInput.minPlaces`; `useForm.serverPrefix`; `useProject().can`; kabuk `permissions` (org + proje); e2e/contract.e2e.mjs
- Sonraki adımın kullanacağı: hakediş formu aynı kalıp (useForm + MoneyInput + `changed` diff); önizleme ucu `/contracts/{id}/claims/preview`
- Çalıştır: bash scripts/e2e.sh (2 senaryo, 12 kontrol)
- Karar: D-094
- Açık/sorun: taraf (firma) yönetim ekranı yok — e2e firmayı SQL ile ekliyor; vitrin onayı

### 05a-hakedis-formu — tamam (168849f)
- Ne var: modules/contract `ClaimForm` (`NewClaim`, `ClaimEdit` edit/correct; canlı önizleme `useDebounced` + `/claims/preview`), `ClaimDetail`, `claimParts` (`ClaimBreakdown`, `Warnings`, `warningKey`); rotalar `/contract/:id/claims/new`, `/contract/claims/:claimId[/edit|/correct]`; `app/form/diff.ts` `changedFields`; sözleşme ayrıntısında "Hakediş ekle" + satırdan ayrıntı
- Sonraki adımın kullanacağı: hakediş satırı → `/contract/claims/{id}`; `ClaimBreakdown` (data-calc öznitelikleri); onay iletişim kutusu `DocumentHeaderView` mantığı
- Çalıştır: bash scripts/e2e.sh (sözleşme + hakediş akışı, 16 kontrol)
- Karar: D-095
- Açık/sorun: vitrin onayı; firma yönetimi ekranı yok
