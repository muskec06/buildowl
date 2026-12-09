# Faz 0 — eski devir notları

## Adım tablosu (faz bitti: 2026-12-09)

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-iskelet | steps/faz-0/01-iskelet.md | tamam |
| 02-hesap-cekirdegi | steps/faz-0/02-hesap-cekirdegi.md | tamam |
| 03-platform-sema | steps/faz-0/03-platform-sema.md | tamam |
| 04-modul-kaydi | steps/faz-0/04-modul-kaydi.md | tamam |
| 05-contract-sema | steps/faz-0/05-contract-sema.md | tamam |
| 06-excel-ice-aktarma | steps/faz-0/06-excel-ice-aktarma.md | tamam |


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

### 03-platform-sema — tamam (65d6f25)
- Ne var: buildowl/core/db.py (`Base`, `OrgScoped`, `make_engine`, `make_sessionmaker`), models.py (Org, Project, User, Role, RolePermission, UserRole, ProjectMember, Parameter, Party, CostCode, Location, WorkItem, AuditLog), audit.py (`acting_as`, otomatik denetim), seed.py (`seed`), migrations/ (0001)
- Sonraki adımın kullanacağı: modül tabloları `OrgScoped` + `<modül>_` önekiyle, aynı Alembic zincirine (env.py'de modül modellerini import etmek gerekecek: 04 manifestten keşif)
- Çalıştır: bash scripts/setup.sh && uv run buildowl migrate && uv run buildowl seed && uv run pytest -q
- Karar: D-025..D-030
- Açık/sorun: GitHub Actions işleri başlamıyor (hesap ödemesi/harcama sınırı; kullanıcı Billing ayarını düzeltmeli), testler yerelde yeşil; alembic.ini yolu repo köküne göre (paketleme Faz 4); izinler roller tohumda boş, 04'te manifestlerden dolacak

### 04-modul-kaydi — tamam (295b98f)
- Ne var: core/registry.py (`Manifest`, `Permission`, `MenuItem`, `DocumentType`, `Subscription`, `Registry`, `registry`), core/events.py (`Event`, `EventBus`, `bus`), core/modules.py (`load_modules`, `enabled_modules`, `set_module_enabled`), core/scaffold.py, core/boundaries.py, göç 0002 (core_org_module), docs/MODULE_GUIDE.md
- Sonraki adımın kullanacağı: `uv run buildowl new-module contract` ile başla; MANIFEST izinleri adım dosyasındaki 4 izin; tablolar `OrgScoped`; göç `uv run alembic revision --autogenerate --rev-id 0003`
- Çalıştır: uv run pytest -q && uv run buildowl check-boundaries
- Karar: D-031..D-035; ara rapor docs/reports/2026-12-08-faz-0-ara.md
- Açık/sorun: GitHub Actions faturalandırma nedeniyle çalışmıyor (kullanıcıda)

### 05-contract-sema — tamam (7b4d316)
- Ne var: modules/contract/models.py (`Contract`, `Claim`), schemas.py (`ContractCreate`, `ClaimCreate`, `ContractSummaryOut`), service.py (`create_contract`, `record_claim`, `list_claims`, `contract_summary`, `claim_rates`), events.py; core/context.py (`ServiceContext`, `require`, `check_org`), core/parameters.py; göç 0003
- Sonraki adımın kullanacağı: içe aktarma servis fonksiyonlarıyla yazar (calc + denetim otomatik); Party/CostCode core'da; v2 okuma kalıbı tests/golden/v2_workbook.py; ödemeler için henüz tablo yok (D-040)
- Çalıştır: uv run pytest -q buildowl/modules
- Karar: D-036..D-041; DB fixture'ları kök conftest.py → tests/db/fixtures.py
- Açık/sorun: belge durumu/numara (Faz 1) yok; GitHub Actions faturalandırma nedeniyle çalışmıyor

### 06-excel-ice-aktarma — tamam (da000c7)
- Ne var: modules/contract/xlsx_import.py (`COLUMNS`, `read_workbook`, `import_workbook`, `ImportReport`), cli `import-xlsx --org --project --dry-run`, core/text.py (`tr_upper`, `normalize_key`); Faz 0 faz-sonu raporu
- Sonraki adımın kullanacağı: core/context.py `ServiceContext` girişten doldurulacak (şimdi CLI/test elle kuruyor); izin adları manifestlerde, rol izinleri core_role_permission'da (tohum yazar)
- Çalıştır: uv run buildowl import-xlsx examples/Sozlesme_Takip_Basit_Ornek_Veri.xlsx --dry-run
- Karar: D-042..D-046 (D-023 gerekçesi düzeltildi)
- Açık/sorun: ödenen avans/ÖDEME GİRİŞİ Faz 5'te; GitHub Actions faturalandırma nedeniyle çalışmıyor
