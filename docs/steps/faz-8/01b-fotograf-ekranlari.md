# Faz 8 / 01b — Şantiye fotoğrafı: galeri + mobil yükleme

**Oku:** 01a devir notu; `apps/web/src/modules/cost` (ekran deseni), `@/design`.

**Amaç:** Telefondan fotoğraf yüklemek ve proje galerisinde süzerek görmek.

**Yapılacaklar**
- Menü `site.menu` (`/site/photos`); kabuk testi.
- Web: galeri (ızgara, süzgeç: tarih/konum/iş kalemi/etiket, büyük görünüm, etiket/not
  düzeltme, silme), mobil yükleme ekranı (kamera girişi, çoklu seçim; istemci ~2K'ya küçültür,
  her dosya ayrı `Idempotency-Key` ile).
- Testler: vitest; e2e (mobil görünümde yükle → galeride gör).

**Bitti sayılır:** telefondan (mobil görünüm) fotoğraf yüklenip galeride süzülerek görülür; push.

**Kapsam dışı:** çevrimdışı kuyruk (02), günlük rapora bağlama (03).
