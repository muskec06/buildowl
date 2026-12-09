# Faz 3 / 03b — Form ve belge başlığı

**Oku:** 03a devir notu; D-077 (idempotency), D-079..D-081 (düzeltme); core/api/documents.py.

**Amaç:** Her modülün kullanacağı form → belge kalıbı.

**Yapılacaklar**
- `Form`: zod şemadan doğrulama, para alanı (Decimal dize, tr-TR girişi), tarih alanı (tr-TR),
  taslak dışı salt okunur, sunucu hata kodlarının alana eşlenmesi (422 `loc` → alan);
  `Idempotency-Key` üretimi.
- `DocumentHeader`: numara, durum rozeti, onay adımları, eylemler (gönder/onayla/reddet/iptal/
  düzelt) — ortak `/api/v1/documents` uçlarıyla; yetkiye göre görünür.
- Hata ve geri al bildirimleri (Toast eylemli).

**Bitti sayılır:** örnek veriyle vitrin sayfasında form + belge başlığı çalışır; birim testleri;
tsc + vitest temiz; push.

**Kapsam dışı:** Sözleşme/hakediş ekranları (04, 05), Excel dışa aktarma (07).
