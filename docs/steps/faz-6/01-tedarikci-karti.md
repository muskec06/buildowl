# Faz 6 / 01 — Tedarikçi kartı (supplier)

**Oku:** PROJECT.md bölüm 3 "supplier", bölüm 5 `Party` (grep); docs/MODULE_GUIDE.md; core `Party`
modeli ve `/api/v1/parties`; D-103 (sağlayıcılar), D-107 (web bölüm yuvası).

**Amaç:** Firma kartı (core `Party`) üzerine tedarikçi/taşeron bilgisi: sınıflandırma, ilgili kişiler,
belgeler; firma yönetimi web'de.

**Yapılacaklar**
- `uv run buildowl new-module supplier`; izinler `supplier.read|write`; Party tablosuna dokunmadan
  `supplier_profile` (party_id 1─1: vergi no, vergi dairesi, adres, IBAN, kategoriler, not),
  `supplier_contact` (ad, görev, telefon, e-posta), belge ekleri (core dosya deposu; geçerlilik
  tarihi; süresi geçen belge uyarısı).
- Çekirdekte firma kartı oluştur/düzenle ucu yoksa core'a eklenir (ad, roller; denetimli); modül
  kartı genişletir. Firma adı tekil (kuruluş içinde, büyük/küçük harf duyarsız).
- API: liste (süzgeç: rol, kategori, ad), ayrıntı, oluştur/düzenle; sağlayıcı `supplier.categories`.
- Web: "Firmalar" listesi + kart (genel, ilgili kişiler, belgeler); sözleşme formundaki firma
  seçicisi aynı kalır; e2e betiğindeki SQL ile firma ekleme kaldırılır (ekrandan).
- Testler: servis + API (izin, org kapsamı, denetim), vitest liste/form.

**Bitti sayılır:** firma ekrandan eklenir, sözleşmede seçilir; pytest + ruff + pyright + web yeşil; push.

**Kapsam dışı:** değerlendirme (05), e-imza, dış sicil sorgusu.
