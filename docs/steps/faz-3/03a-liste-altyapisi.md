# Faz 3 / 03a — Liste altyapısı

**Oku:** PROJECT.md bölüm 4 (Liste maddesi), bölüm 8 (Kalıplar); D-074, D-078; 02 devir notu.

**Amaç:** Her modülün kullanacağı liste kalıbı (03 adımı ikiye bölündü: 03a liste, 03b form + belge başlığı).

**Yapılacaklar**
- `DataTable`: TanStack Table, imleçli sonsuz kaydırma (`useInfiniteQuery`), süzme, sıralama,
  sütun seçimi, kayıtlı görünüm, klavye gezinme (ok tuşları + Enter), sıkı/geniş yoğunluk.
- Kayıtlı görünüm: kullanıcı başına, çekirdekte saklanır (`/api/v1/views` küçük uç, denetimli).
- Boş durum, iskelet, hata durumları.

**Bitti sayılır:** örnek veriyle vitrin sayfasında liste çalışır; birim testleri; pytest + ruff +
pyright + tsc + vitest temiz; push.

**Kapsam dışı:** Form, DocumentHeader (03b); sözleşme/hakediş ekranları (04, 05); Excel (07).
