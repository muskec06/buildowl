# Faz 3 / 07b — Liste görünümünden dışa aktarma + Faz 3 kapanışı

**Oku:** PROJECT.md bölüm 4 (Liste: Excel dışa aktarma); 03a ve 07a devir notları.

**Amaç:** Sözleşme ve hakediş listeleri, ekrandaki görünümle (seçili sütunlar, süzgeç, sıralama)
Excel'e.

**Yapılacaklar**
- Çekirdek tablo yazıcısı (başlık, para/tarih/oran biçimi) — modül sütun tanımını verir.
- `GET /api/v1/contract/contracts/export.xlsx`, `/claims/export.xlsx` (liste süzgeçleri + `columns`);
  başlıklar sunucu i18n kataloğundan (tr/en).
- Tutar izni yoksa tutar sütunları çıkarılır.
- `DataTable` araç çubuğunda "Excel" düğmesi (görünür sütunlar + süzgeç URL'ye).
- Faz 3 sonu: STATUS'ta Faz 3 tamam, Faz 4 adım dosyaları (PROJECT.md bölüm 12), faz raporu.

**Bitti sayılır:** dışa aktarılan liste satır/sütun sayısı ve tutarları API ile aynı (test);
tsc + vitest temiz; push.

**Kapsam dışı:** PDF, içe aktarma değişiklikleri.
