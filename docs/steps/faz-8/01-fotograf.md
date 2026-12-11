# Faz 8 / 01 — Şantiye fotoğrafı (yükleme, etiket, galeri)

**Oku:** Faz 7 son devir notları; PROJECT.md bölüm 5 ("Photo"), bölüm 9 (fotoğraf, mobil);
`buildowl/core/files.py`, `storage.py` (S3 arayüzü, önizleme), D-109 (modül kaydına ek).

**Amaç:** Şantiyeden telefonla fotoğraf yüklemek, etiketlemek ve proje galerisinde görmek.

**Yapılacaklar**
- `uv run buildowl new-module site`; izinler `site.read`, `site.photo.upload` (site, editor,
  admin), `site.photo.manage` (silme/etiket düzeltme).
- Tablo `site_photo`: proje, core dosya, çekim zamanı (UTC), yükleyen, konum (`Location`), iş
  kalemi, gider türü (isteğe bağlı), etiketler, not. Göç.
- Yükleme: istemci ~2K'ya küçültür; sunucu önizleme üretir; üst veri (proje, yükleyen, çekim
  zamanı, gider türü) dosyaya da yazılır; sabit adlandırma kuralı DECISIONS'a.
- Uçlar: yükle (`Idempotency-Key`), liste (süzgeç: tarih, konum, iş kalemi, etiket; imleçli),
  etiket düzelt, sil.
- Web: galeri (ızgara, süzgeç, büyük görünüm), mobil yükleme ekranı (kamera girişi, çoklu).
- Testler: API + vitest.

**Bitti sayılır:** telefondan (mobil görünüm) fotoğraf yüklenip galeride süzülerek görülür; push.

**Kapsam dışı:** çevrimdışı kuyruk (02), günlük rapora bağlama (03).
