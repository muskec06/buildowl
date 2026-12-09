# Faz 2 / 01 — Sözleşme API

**Oku:** PROJECT.md bölüm 4 (API maddesi), bölüm 6 (sözleşme özeti); D-068, D-070; MODULE_GUIDE.

**Amaç:** Sözleşmeler HTTP üzerinden listelenir, oluşturulur, düzenlenir (taslakta), onaya gönderilir.

**Yapılacaklar**
- Modül yönlendiricisi manifestten bağlanır (`Manifest.router`); kapalı modülün uçları 404;
  çekirdekte modül adı geçmez. `/api/v1/contract/contracts`.
- Ortak API altyapısı (core/api): imleçli liste + `updated_after`, `Idempotency-Key` (yazma
  uçları, kullanıcı başına saklanan yanıt), hata kodu eşlemesi (NotFound 404, PermissionDenied
  403, SegregationOfDuties/NotEligible 403 ayrı kodla, InvalidTransition/DocumentLocked 409,
  AmountRequired 422).
- Uçlar: liste (süzme: proje, taraf, birim, durum), ayrıntı (özet + belge durumu), oluştur,
  taslağı güncelle, onaya gönder (`submit_contract`), onayla/reddet, iptal + düzeltme.
- Tutar alanları `mask_amounts` ile; yanıt şemaları OpenAPI'de adlı.
- Belge ortak uçları (core): yorum, geçmiş, ekler (`/api/v1/files`), bekleyen onaylarım.

**Bitti sayılır:** HTTP testleri: CRUD, taslak dışı düzenleme reddi, onay akışı, maskeleme,
idempotent tekrar, kapalı modül 404; push.

**Kapsam dışı:** Hakediş uçları (02), özet/uyarılar (03), ekranlar (Faz 3), ödeme (Faz 5).
