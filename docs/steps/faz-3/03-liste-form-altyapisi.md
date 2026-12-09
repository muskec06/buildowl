# Faz 3 / 03 — Liste ve form altyapısı

**Oku:** PROJECT.md bölüm 4 (Liste maddesi), bölüm 8 (Kalıplar); D-074, D-078; 02 devir notu.

**Amaç:** Her modülün kullanacağı liste → ayrıntı → form kalıbı.

**Yapılacaklar**
- `DataTable`: TanStack Table, imleçli sonsuz kaydırma, süzme, sıralama, sütun seçimi, kayıtlı
  görünüm (kullanıcı başına, çekirdekte saklanır — gerekirse küçük API ucu), klavye gezinme,
  sıkı/geniş yoğunluk.
- `Form`: zod/pydantic şemadan doğrulama, para alanı (Decimal dize, tr-TR girişi), tarih alanı,
  taslak dışı salt okunur, sunucu hata kodlarının alana eşlenmesi; `Idempotency-Key` üretimi.
- `DocumentHeader`: numara, durum rozeti, onay adımları, eylemler (gönder/onayla/reddet/iptal/
  düzelt) — ortak `/api/v1/documents` uçlarıyla.
- Boş durum, iskelet, hata ve geri al bildirimleri.

**Bitti sayılır:** örnek veriyle vitrin sayfasında liste + form + belge başlığı çalışır; birim
testleri; tsc + vitest temiz; push.

**Kapsam dışı:** Sözleşme/hakediş ekranları (04, 05), Excel dışa aktarma (07).
