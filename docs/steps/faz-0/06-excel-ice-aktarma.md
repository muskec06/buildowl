# Faz 0 / 06 — Excel içe aktarma

**Amaç:** `buildowl import-xlsx <dosya>`: v2 ve basit Excel biçimini okuyup veritabanına yazar.

**Yapılacaklar**
- SÖZLEŞMELER ve HAKEDİŞ sayfalarını oku (başlık satırından sütun eşleme; sayfa düzenini
  koda gömme, eşlemeyi tek tabloda tut). Firma → Party, birim → CostCode.
- İçe aktarma sonrası doğrulama: veritabanı toplamları = Excel ÖZET toplamları; fark varsa satır listesi.
- Kuru çalıştırma (`--dry-run`) ve yinelenen içe aktarmada çift kayıt olmaması.
- Faz 0 kapısı: faz sonu raporu; Faz 1 tablosunu STATUS'a kur.

**Bitti sayılır:** iki örnek dosya içe aktarılır, toplamlar tutar; testler yeşil; rapor; push.

**Kapsam dışı:** ÖDEME GİRİŞİ sayfası (Faz 5), Excel dışa aktarma (Faz 3).
