# Yeni modül ekleme — kontrol listesi

Kurallar: PROJECT.md bölüm 4. Modül yalnız `buildowl.core` ve `buildowl.calc`'a bağımlıdır.

1. `uv run buildowl new-module <ad>` → `buildowl/modules/<ad>/` iskeleti
   (`manifest.py`, `models.py`, `schemas.py`, `service.py`, `api.py`, `events.py`, `tests/`).
2. **Manifest** (`MANIFEST`): ad = paket adı; sürüm; `label_key` (i18n).
   - İzinler `<ad>.<nesne>.<eylem>`; `roles=` varsayılan verilen temel roller
     (viewer, editor, approver, finance, purchasing, site, admin). Tohum bunları rollere yazar.
   - Menü, pano bileşeni, asistan aracı: her biri manifestte tanımlı bir izne bağlı.
   - Belge türü: kod `<ad>.<tür>`, numara öneki 2–5 büyük harf, tüm modüllerde tekil.
   - Olaylar: yayınlanan adlar `publishes`'ta ve `events.py`'de sabit; dinlenenler
     `subscriptions=(Subscription("<olay>", "paket.modul:fonksiyon"),)`.
     İşleyici imzası `async def f(event: Event, session: AsyncSession) -> None`;
     yayınlayanın işleminde çalışır, hata tüm yazmayı geri alır. Kapalı modülün işleyicisi çalışmaz.
3. **Tablolar** (`models.py`): `class X(OrgScoped, Base)`, ad `<ad>_<nesne>`, uygunsa `project_id`.
   Para `Numeric(18, 2)`, oran `Numeric(9, 6)`. Göç: `uv run alembic revision --autogenerate
   -m "<ad> ..."` (tek zincir; env.py modül modellerini manifestten bulur).
4. **Servis** (`service.py`): dışarıya açık tek arayüz; yetki denetimi burada; tutarlar `calc`'tan.
   Başka modülün tablosuna/iç koduna dokunma: onun `service`'ini çağır veya olayını dinle.
5. **Yasaklar**: çekirdekte modül adıyla `if`; modülde özel stil; koda gömülü arayüz metni;
   onaylı belgeyi değiştirmek (iptal + yeni belge).
6. **Kontrol**: `uv run buildowl check-boundaries` boş; `uv run pytest -q`; `uv run ruff check --quiet`;
   `uv run pyright`. Kuruluşta açmak: `set_module_enabled(session, org_id, "<ad>", True)`
   (tohum yeni modülleri açık ekler).
