# Faz 0 / 04 — Modül kaydı

**Oku:** PROJECT.md bölüm 4 (modül sözleşmesi).

**Amaç:** Modüllerin kendini tanıttığı altyapı; bundan sonra her modül aynı kalıpla eklenir.

**Yapılacaklar**
- `core/registry.py`: Manifest (ad, sürüm, izinler, menü, belge türleri, pano bileşenleri,
  asistan araçları), keşif, kuruluş bazında aç/kapa.
- `core/events.py`: süreç içi olay yolu (yayınla / dinle), olay adları sabitleri.
- `buildowl new-module <ad>` iskelet üretici; docs/MODULE_GUIDE.md (tek sayfa kontrol listesi).
- Sınır testi: modüller arası doğrudan import'u yakalayan test (import-linter veya eşdeğeri).

**Bitti sayılır:** örnek modül üretilir, kaydolur, sınır testi ihlali yakalar; push.

**Kapsam dışı:** Gerçek modül içeriği, API yönlendirme (Faz 1–2).
