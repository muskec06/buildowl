# Faz 5 / 03 — Nakit akışı

**Oku:** PROJECT.md bölüm 6 (proje maliyeti notu: nakit akışı KDV dahil) (grep); faz-5/01–02 devir
notları; contract pano bileşenleri (D-097); core/xlsx.py.

**Amaç:** Proje için aylık nakit çıkışı: gerçekleşen ödemeler ve önümüzdeki dönem yükümlülükleri.

**Yapılacaklar**
- calc: `cash_flow(...)` saf fonksiyon, aylık (ay sonu) kırılım, KDV dahil: ödenen (onaylı
  ödemeler), vadesi gelecek çekler, ödenmemiş onaylı hakediş borcu (kalan borç), kümülatif.
- API: `/api/v1/finance/cash-flow?project_id=&from=&to=`; Excel dışa aktarma (core xlsx).
- Pano bileşeni `finance.cashflow` (manifest, rol: finance/admin varsayılan); tek eksen, en fazla
  2 seri, tablo görünümü (D-097).
- Testler: calc kenar durumları (ay sınırı, iptal edilmiş ödeme, karşılıksız çek), API.

**Bitti sayılır:** örnek projede aylık nakit akışı toplamları ödemeler + çeklerle tutarlı
(otomatik test); push.

**Kapsam dışı:** gelir (işveren hakedişi) tarafı, döviz, tahmin modeli.
