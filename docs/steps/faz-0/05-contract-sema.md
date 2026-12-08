# Faz 0 / 05 — Contract şeması

**Oku:** PROJECT.md bölüm 5 (Contract, Claim).

**Amaç:** İlk gerçek modül: `modules/contract` tabloları ve manifesti.

**Yapılacaklar**
- `contract_contract`, `contract_claim` (hesaplanan + elle girilen kesinti alanları), göç.
- Manifest: izinler (`contract.read`, `contract.write`, `contract.claim.write`, `contract.claim.approve`).
- Servis: hakediş kaydında calc çağrısı; özet sorgusu calc ile.

**Bitti sayılır:** elle girilen örnek veriyle özet calc sonucuyla eşleşir; testler yeşil; push.

**Kapsam dışı:** Ödeme (Faz 5, finance), ek iş / kesin hesap (Faz 9), API uçları (Faz 2).
