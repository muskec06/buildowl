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
   - Başka modülün verisini okumak: tüketici bir ad belirler (`<tüketici>.<ne>`, ör.
     `contract.payments`), sağlayan modül manifestte `provides=(Provider("<ad>", "paket.modul:f"),)`
     yazar; tüketici `await core.providers.gather(session, ctx, "<ad>", **kw)` ile açık
     modüllerin yanıt listesini alır (yoksa `[]`). Yanıt calc türü veya düz değer, ORM satırı
     değil; işleyici `ctx.org_id` ile sınırlar, yetkiyi çağıran denetler (D-103).
     İki modülü birlikte sınayan testler `tests/integration/` altında (modül testi başka
     modülü içe aktaramaz).
   - Belgesiz kayda dosya eklemek: `attachables=(Attachable("<ad>.<kayıt>", read=, write=,
     owner="paket.modul:f"),)`; `f(session, ctx, entity_id)` kaydın proje kimliğini (yoksa None)
     döner, kayıt yoksa NotFound. Dosya uçları `entity`, `entity_id` alır; web'de
     `app/files/Attachments` (D-109).
3. **Tablolar** (`models.py`): `class X(OrgScoped, Base)`, ad `<ad>_<nesne>`, uygunsa `project_id`.
   Para `Numeric(18, 2)`, oran `Numeric(9, 6)`. Göç: `uv run alembic revision --autogenerate
   -m "<ad> ..."` (tek zincir; env.py modül modellerini manifestten bulur).
4. **Servis** (`service.py`): dışarıya açık tek arayüz; yetki denetimi burada; tutarlar `calc`'tan.
   Başka modülün tablosuna/iç koduna dokunma: onun `service`'ini çağır veya olayını dinle.
4b. **API** (`api.py`): `router = APIRouter(prefix="/api/v1/<ad>")`, manifestte
   `router="buildowl.modules.<ad>.api:router"`; kapalı modülde uçlar 404 döner. Listeler
   `Page[T]` + `encode_cursor/decode_cursor` + `updated_after`; yazma uçları `IdempotencyDep` ile
   `await idem.remember(status, yanıt)`; hatalar domain istisnası (kodlar `core/api/common.ERRORS`).
   Onay/ret/iptal/yorum/geçmiş ortak `/api/v1/documents/{id}` uçlarındadır; modül yalnız
   oluştur, taslağı düzenle, onaya gönder (onay tutarıyla) ve düzeltme uçlarını yazar.
4c. **Web menüsü**: manifestte `menu=(MenuItem(key="<ad>.menu", path="/<ad>", permission=...),)`;
   kabuk `/api/v1/shell`'den okur, etiket web i18n kataloğundaki anahtardır (tr + en).
   Ekranlar `apps/web/src/modules/<ad>/routes.tsx` (varsayılan dışa aktarım), kayıt
   `apps/web/src/modules/index.ts` `MODULE_SCREENS`; kabuk modülü `/<ilk-yol-parçası>/*` altına bağlar.
   Belge tipine `web_path="/<ad>/.../{entity_id}"` verilirse onay kutusu belgeye bağlantı kurar.
   Başka modülün ekranına bölüm: `MODULE_SECTIONS["<yuva>"]` + `<Slot>` (D-107).
   Pano: `widgets=(DashboardWidget("<ad>.<parça>", "<ad>.read", order=, size="half|full",
   roles=(...)),)`; web'de `MODULE_WIDGETS["<ad>.<parça>"]` (props `projectId, basis, today`),
   başlık i18n anahtarı `widget.<ad>.<parça>`; grafik yalnız tasarımdaki `Chart` ile (D-097).
4d. **Listenin Excel'i** (`list_export.py`): sütunlar `Spec` (web'deki sütun kimliği → i18n anahtarı,
   tür), satırlar `core/list_export.list_xlsx`; uç `@router.get("/export/<liste>.xlsx",
   **XLSX_ROUTE)`; web'de `DataTable`'a `exportHref`. Süzgeci tarayıcıda çalışan kısa liste
   `view=filters` verir. Başlık metinleri modülün `i18n/` kataloğundadır (D-165).
4e. **Tarih hatırlatması**: `Provider("core.due", ...)`; `core/reminders.Due` listesi döner (yaklaşan ve
   geciken kayıtlar), metinler `reminder.<kod>.soon|late` iki katalogda da bulunur (D-170).
4f. **Arama ve proje karşılaştırması**: `Provider("core.search", ...)` (`core/search.Hit`; `matches` ve
   `readable` ile, tutarsız) ve `Provider("core.project_overview", ...)` (`core/overview.Metric`;
   modülün kendi ekranındaki fonksiyonla, D-173).
5. **Yasaklar**: çekirdekte modül adıyla `if`; modülde özel stil; koda gömülü arayüz metni;
   onaylı belgeyi değiştirmek (iptal + yeni belge).
6. **Kontrol**: `uv run buildowl check-boundaries` boş; `uv run pytest -q`; `uv run ruff check --quiet`;
   `uv run pyright`. Kuruluşta açmak: `set_module_enabled(session, org_id, "<ad>", True)`
   (tohum yeni modülleri açık ekler).
