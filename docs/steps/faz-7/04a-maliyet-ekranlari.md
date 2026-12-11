# Faz 7 / 04a — Maliyet ekranları

**Oku:** 01–03 devir notları; `apps/web/src/modules/procurement` (ekran örneği); D-106, D-107.

**Amaç:** Bütçe, gider ve maliyet özetinin web'de kullanılması.

**Yapılacaklar**
- Menü "Maliyet" `/cost` (özet) ve "Giderler" `/cost/expenses` (izin `cost.read`; şantiye görmez).
- Maliyet özeti: gider türü ağacı tablo (bütçe / taahhüt / gerçekleşen / kalan / bitiş tahmini /
  sapma / ödenen; eksi sapma uyarı rengi), "gider türü yok" ve toplam satırı, kaynaklar tablosu
  (sözleşme / sipariş / gider), üstte `Stat` kutuları.
- Bütçe: liste, form (tüm gider türleri ağaç tablo, tutar girişi; revizyon güncel bütçeden
  dolar), ayrıntı (belge başlığı, satırlar, ağaç toplamları).
- Gider: liste (durum süzgeci), form (tarih, gider türü, firma isteğe bağlı, KDV hariç tutar,
  KDV oranı, belge no), ayrıntı (belge başlığı, KDV dahil tutar).
- i18n tr + en; vitest.

**Bitti sayılır:** ekranlar vitest'te; tsc + eslint temiz; push.

**Kapsam dışı:** pano bileşeni, Excel, e2e, faz kapanışı (04b).
