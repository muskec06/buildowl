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

### 02-hesap-cekirdegi — tamam (c91e2a1)
- Ne var: buildowl/calc/money.py (`round_money`, `money`, `percent_of`, `ratio`), claim.py (`calculate_claim`, `ClaimRates`, `ClaimOverrides`, `advance_rate`), contract.py (`summarize_contract`, `ContractTerms`, `Payment`, `DurationStatus`), warnings.py (`contract_warnings`, `WarningCode`)
- Sonraki adımın kullanacağı: 06'da Excel içe aktarma, tests/golden/v2_workbook.py okuma kalıbını (float→`Decimal(repr(x))`, formül hücresi = hesaplanan, sabit = elle girilen) kullanabilir
- Çalıştır: uv run pytest -q tests/golden tests/calc
- Karar: D-022 (altın girdi xlsx'ten okunur), D-023 (diğer kesinti = damga + diğer), D-024 (uyarı kodları)
- Açık/sorun: v2'de tek ödeme (avans) var; hakediş ödemesi/kalan borç yalnız birim testte sınandı
