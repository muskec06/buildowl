# Faz 0 / 02 — Hesap çekirdeği

**Oku:** PROJECT.md bölüm 6.

**Amaç:** `buildowl/calc`: hakediş satırı, sözleşme özeti, uyarılar — saf fonksiyonlar.

**Yapılacaklar**
- `money.py` (Decimal, yuvarlama), `claim.py` (kesintiler, KDV, tevkifat, ödenecek; elle
  girilen değer hesaplananı ezer), `contract.py` (özet, süre durumu), `warnings.py`.
- Altın test: bölüm 6'daki v2 toplamları (girdi satırları test verisi olarak tests/golden/
  altına anonim adlarla yazılır; firma adı girmez).
- Özellik testleri: Σ kesinti + net = brüt; yuvarlama sınırları.

**Bitti sayılır:** altın testler kuruşu kuruşuna tutar; pyright strict temiz; push.

**Kapsam dışı:** Veritabanı, Excel okuma, maliyet ve nakit akışı hesapları.
