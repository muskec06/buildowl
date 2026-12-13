# Faz 11 / 03 — Hesap açıklaması ve rapor metni

**Oku:** 02 devir notu; `buildowl/calc` (hakediş hesabının adımları); özet panosu.

**Amaç:** "Bu hakediş neden bu tutar?" sorusuna adım adım açıklama ve dönem raporu taslağı.

**Yapılacaklar**
- Hakediş hesap açıklaması aracı: calc fonksiyonlarının ara değerlerini (brüt, kesintiler,
  KDV, tevkifat, net) satır satır döndüren saf fonksiyon + araç; rakamlar yalnız calc'tan.
- Rapor taslağı: proje + dönem için aylık durum metni (araç çıktılarından; şablon i18n);
  ekranda "taslak" olarak gösterilir, kopyala / Word'e aktar; kaydetme yok.
- Kullanım yardımı: ekran ve menü bilgisi araçla (`describe_screens`), yönlendirme bağlantısı.
- Testler: açıklama satırlarının toplamı hakediş tutarına eşit (altın test verisiyle), metin
  içindeki her rakam araç çıktısında var.

**Bitti sayılır:** testler ve e2e yeşil.

**Kapsam dışı:** belge oluşturma / yazma, zamanlanmış rapor gönderimi.
