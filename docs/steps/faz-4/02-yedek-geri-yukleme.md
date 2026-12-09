# Faz 4 / 02 — Yedek ve geri yükleme

**Oku:** PROJECT.md bölüm 7 "İşletim" (grep); faz-4/01 devir notu; core/storage arayüzü.

**Amaç:** Doğrulanmış yedek: veri kaybı olmadan geri dönülebilsin.

**Yapılacaklar**
- `buildowl backup`: pg_dump (özel biçim) + dosya deposu manifesti (anahtar, boyut, sağlama)
  + sürüm bilgisi; tek klasör/arşiv, tarih damgalı (UTC).
- Her yedek geçici veritabanına açılıp doğrulanır (tablo sayıları, göç sürümü, örnek toplam:
  proje özetleri yedek öncesiyle aynı).
- `buildowl restore <yedek>`: boş veritabanına geri yükleme; dosya manifesti ile depo karşılaştırma.
- Günlük zamanlanmış yedek (compose içinde zamanlayıcı) + elle; saklama süresi ayarla.

**Bitti sayılır:** yedek → boş veritabanına geri yükle → proje özetleri ve dosya sayısı aynı
(otomatik test); push.

**Kapsam dışı:** uzak yedek hedefi seçimi (dış hizmet: sor), yükseltme (03).
