# Faz 1 / 03 — Dosya deposu

**Oku:** PROJECT.md bölüm 7 (İşletim → Dosyalar); D-008.

**Amaç:** Ek ve fotoğraflar sağlayıcıdan bağımsız S3 uyumlu bir arayüz arkasında saklanır.

**Yapılacaklar**
- `core/storage`: `ObjectStore` arayüzü (put/get/delete/presigned URL); uygulamalar: yerel disk ve
  S3 uyumlu (yapılandırmadan seçilir). Testte yerel disk veya bellek.
- Ek kaydı: belgeye/projeye bağlı dosya meta verisi (ad, tür, boyut, sha256, yükleyen, org_id/project_id).
- Görüntü önizleme: küçük resim üretimi (Pillow), EXIF tarih/konum okuma, yön düzeltme.
- Boyut/tür sınırları; aynı içerik tekrar yüklenince sha256 ile tekilleştirme.
- Yetki: eki görmek, bağlı belgeyi görme iznine bağlı.

**Bitti sayılır:** yükle → listele → indir → sil akışı ve yetki reddi test edilir; push.

**Kapsam dışı:** Galeri/etiket ekranı (Faz 8), çevrimdışı yükleme kuyruğu (Faz 8), sağlayıcı seçimi (Faz 4).
