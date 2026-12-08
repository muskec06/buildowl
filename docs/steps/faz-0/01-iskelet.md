# Faz 0 / 01 — İskelet

**Önce:** PROJECT.md bölüm 13'teki açık kararları kullanıcıya sor; yanıtları DECISIONS.md'ye yaz
(D-001 ve D-009 onayı dahil). Yanıt gelmeden koda başlama.

**Amaç:** Boş ama çalışan proje iskeleti; sonraki adımlar yalnız içini doldurur.

**Yapılacaklar**
- pyproject.toml (uv, ruff, pytest, pyright), paket düzeni: `buildowl/core`, `buildowl/calc`,
  `buildowl/modules/`, `tests/`; `buildowl` CLI girişi (boş komutlar).
- scripts/setup.sh (uv sync + yerel PostgreSQL), scripts/progress.py, docs/reports/TEMPLATE.md.
- GitHub Actions: ruff + pytest (hızlı testler).
- Faz 1 adım dosyaları (docs/steps/faz-1/, PROJECT.md bölüm 12'den).
- Lisans dosyası (karara göre).

**Bitti sayılır:** `bash scripts/setup.sh && uv run pytest -q && uv run ruff check --quiet` yeşil; push.

**Kapsam dışı:** Hesap kuralları, tablolar, web (apps/web Faz 3'te kurulur).
