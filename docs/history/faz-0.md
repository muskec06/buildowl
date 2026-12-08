# Faz 0 — eski devir notları

### planlama — tamam (ilk commit)
- Ne var: docs/PROJECT.md (rev. 2), CLAUDE.md, DECISIONS.md, Faz 0 adım dosyaları, examples/*.xlsx
- Sonraki adımın kullanacağı: PROJECT.md bölüm 4 (modül sözleşmesi), bölüm 6 (hesap kuralları)
- Açık/sorun: PROJECT.md bölüm 13'teki 10 açık karar henüz sorulmadı; yığın (D-001) onay bekliyor

### 01-iskelet — tamam (3b2e139)
- Ne var: pyproject.toml (uv, ruff, pytest, pyright strict core/calc), buildowl/{core,calc,modules}, buildowl/cli.py (`main`, boş komutlar), scripts/setup.sh, scripts/progress.py, .github/workflows/ci.yml, LICENSE, docs/reports/TEMPLATE.md, docs/steps/faz-1/
- Sonraki adımın kullanacağı: `buildowl/calc/` (boş paket), pytest `slow` işareti (altın testler için)
- Çalıştır: bash scripts/setup.sh && uv run pytest -q -m "not slow"
- Karar: bölüm 13 yanıtları D-013..D-021 (yığın ve mobil onaylı, tescilli lisans, tek firma + çok kiracıya hazır, fatura yok)
- Açık/sorun: Python bağımlılıkları (FastAPI, SQLAlchemy ...) kullanıldıkları adımda eklenecek; ruff RUF001-003 Türkçe metin için kapalı
