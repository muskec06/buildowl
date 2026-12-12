# Faz 8 / 01a — Şantiye fotoğrafı: modül + API

**Oku:** Faz 7 son devir notları; PROJECT.md bölüm 5 ("Photo"), bölüm 9 (fotoğraf, mobil);
`buildowl/core/files.py`, `filetypes.py`, D-109 (modül kaydına ek).

**Amaç:** Şantiye fotoğrafını sunucuda saklamak, etiketlemek, süzerek listelemek.

**Yapılacaklar**
- `uv run buildowl new-module site`; izinler `site.read`, `site.photo.upload` (site, editor,
  admin), `site.photo.manage` (başkasının fotoğrafını silme/düzeltme).
- Tablo `site_photo`: proje, core dosya, çekim zamanı (UTC), yükleyen, konum (`Location`), iş
  kalemi, gider türü (isteğe bağlı), etiketler, not. Göç.
- Yükleme: sunucu önizleme üretir (core); üst veri (proje, yükleyen, çekim zamanı, gider türü)
  JPEG EXIF'e de yazılır; sabit adlandırma kuralı DECISIONS'a.
- Uçlar: yükle (`Idempotency-Key`, aynı içerik tekrar gelirse mevcut kayıt), liste (süzgeç:
  tarih, konum, iş kalemi, etiket; imleçli), tek kayıt, düzelt (etiket/not/konum), sil.
- Testler: API.

**Bitti sayılır:** API testleri yeşil; push.

**Kapsam dışı:** web ekranları (01b), çevrimdışı kuyruk (02), günlük rapora bağlama (03).
