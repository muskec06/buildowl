

### 04a-sozlesme-liste-ayrinti — tamam (d09f4b7)
- Ne var: web modules/contract (`ContractList` süzgeç + kayıtlı görünüm, `ContractDetail` belge başlığı + özet + uyarılar + hakediş tablosu + bağlam paneli, `routes.tsx`), `modules/index.ts` `MODULE_SCREENS`, app/reference (`useParties`, `useCostCodes`); çekirdek `core/api/reference.py` (`/parties`, `/cost-codes`); `TableViewState.params`
- Sonraki adımın kullanacağı: rota ekleme `modules/contract/routes.tsx`; ayrıntı sorgu anahtarı `["document-owner","contract",id]`; `DocumentHeader` `onEdit/onCorrect` henüz bağlı değil
- Çalıştır: cd apps/web && pnpm test ; uv run pytest -q tests/db/test_reference_api.py
- Karar: D-093
- Açık/sorun: vitrin kullanıcı onayı
