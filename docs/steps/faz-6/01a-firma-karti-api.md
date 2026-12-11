# Faz 6 / 01a — Firma kartı ve tedarikçi API'si

**Oku:** PROJECT.md bölüm 3 "supplier", bölüm 5 `Party` (grep); docs/MODULE_GUIDE.md; core `Party`
ve `/api/v1/parties`; D-103.

**Amaç:** Firma kartı (core `Party`) yazılabilir; supplier modülü kartı tedarikçi bilgisiyle genişletir.

**Yapılacaklar**
- Core `parties.py`: oluştur/düzenle/ayrıntı (`/api/v1/parties` POST, GET/PATCH `{id}`), izinler
  `core.parties.read|write`, ad kuruluşta tekil (büyük/küçük harf ve boşluk yok sayılır), denetimli.
- `uv run buildowl new-module supplier`; izinler `supplier.read|write`; tablolar
  `supplier_profile` (1─1: vergi dairesi, IBAN, ödeme koşulu, kategoriler), `supplier_contact`,
  `supplier_document` (tür, no, düzenleme/geçerlilik tarihi; geçerlilik durumu: açık, geçerli,
  30 gün içinde bitiyor, süresi geçmiş).
- API `/api/v1/supplier`: liste (rol, kategori, arama, belge uyarısı süzgeci), ayrıntı, profil,
  kişi ve belge ekle/düzenle/sil, kullanılan kategoriler; menü "Firmalar".
- Yükseltme betiği `seed` de çalıştırır (yeni izinler varsayılan rollere).
- Testler: core kart (tekil ad, izin, denetim), modül API (profil, kişi, belge durumu, süzgeçler,
  izin, modül kapalı).

**Bitti sayılır:** pytest + ruff + pyright + web tsc/vitest yeşil; push.

**Kapsam dışı:** ekranlar ve belge dosyası (01b), değerlendirme (05).
