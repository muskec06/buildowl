

### 04b-sozlesme-formu — tamam (3a9d4e6)
- Ne var: modules/contract/ContractForm (`mode` create/edit/correct; `fromContract`, `toBody`, `changed`), rotalar `/contract/new`, `/:id/edit`, `/:id/correct`; `DocumentHeader.onCorrectPage` + görünümde `direct`; format `shiftDecimal`; `MoneyInput.minPlaces`; `useForm.serverPrefix`; `useProject().can`; kabuk `permissions` (org + proje); e2e/contract.e2e.mjs
- Sonraki adımın kullanacağı: hakediş formu aynı kalıp (useForm + MoneyInput + `changed` diff); önizleme ucu `/contracts/{id}/claims/preview`
- Çalıştır: bash scripts/e2e.sh (2 senaryo, 12 kontrol)
- Karar: D-094
- Açık/sorun: taraf (firma) yönetim ekranı yok — e2e firmayı SQL ile ekliyor; vitrin onayı
