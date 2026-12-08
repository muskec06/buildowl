# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-0/06-excel-ice-aktarma
**Rapor sayacı:** 1/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-08-faz-0-ara.md
**Tamamlanan fazlar:** yok

## Fazlar

| Faz | Ad | Adım | Durum |
| --- | --- | --- | --- |
| 0 | Temel | 6 | aktif |
| 1 | Platform | 5 | bekliyor |
| 2 | Contract API | 3 | bekliyor |
| 3 | Web temel | 7 | bekliyor |
| 4 | Pilot kurulum | 3 | bekliyor |
| 5 | Finance | 4 | bekliyor |
| 6 | Procurement + Supplier | 5 | bekliyor |
| 7 | Cost | 4 | bekliyor |
| 8 | Site + mobil | 5 | bekliyor |
| 9 | Schedule + Contract+ | 5 | bekliyor |
| 10 | Ops+ | 3 | bekliyor |
| 11 | Assistant | 4 | bekliyor |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 0 — Temel

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-iskelet | steps/faz-0/01-iskelet.md | tamam |
| 02-hesap-cekirdegi | steps/faz-0/02-hesap-cekirdegi.md | tamam |
| 03-platform-sema | steps/faz-0/03-platform-sema.md | tamam |
| 04-modul-kaydi | steps/faz-0/04-modul-kaydi.md | tamam |
| 05-contract-sema | steps/faz-0/05-contract-sema.md | tamam |
| 06-excel-ice-aktarma | steps/faz-0/06-excel-ice-aktarma.md | bekliyor |

## Devir notları (son 3)

### 05-contract-sema — tamam (7b4d316)
- Ne var: modules/contract/models.py (`Contract`, `Claim`), schemas.py (`ContractCreate`, `ClaimCreate`, `ContractSummaryOut`), service.py (`create_contract`, `record_claim`, `list_claims`, `contract_summary`, `claim_rates`), events.py; core/context.py (`ServiceContext`, `require`, `check_org`), core/parameters.py; göç 0003
- Sonraki adımın kullanacağı: içe aktarma servis fonksiyonlarıyla yazar (calc + denetim otomatik); Party/CostCode core'da; v2 okuma kalıbı tests/golden/v2_workbook.py; ödemeler için henüz tablo yok (D-040)
- Çalıştır: uv run pytest -q buildowl/modules
- Karar: D-036..D-041; DB fixture'ları kök conftest.py → tests/db/fixtures.py
- Açık/sorun: belge durumu/numara (Faz 1) yok; GitHub Actions faturalandırma nedeniyle çalışmıyor

### 04-modul-kaydi — tamam (295b98f)
- Ne var: core/registry.py (`Manifest`, `Permission`, `MenuItem`, `DocumentType`, `Subscription`, `Registry`, `registry`), core/events.py (`Event`, `EventBus`, `bus`), core/modules.py (`load_modules`, `enabled_modules`, `set_module_enabled`), core/scaffold.py, core/boundaries.py, göç 0002 (core_org_module), docs/MODULE_GUIDE.md
- Sonraki adımın kullanacağı: `uv run buildowl new-module contract` ile başla; MANIFEST izinleri adım dosyasındaki 4 izin; tablolar `OrgScoped`; göç `uv run alembic revision --autogenerate --rev-id 0003`
- Çalıştır: uv run pytest -q && uv run buildowl check-boundaries
- Karar: D-031..D-035; ara rapor docs/reports/2026-12-08-faz-0-ara.md
- Açık/sorun: GitHub Actions faturalandırma nedeniyle çalışmıyor (kullanıcıda)

### 03-platform-sema — tamam (65d6f25)
- Ne var: buildowl/core/db.py (`Base`, `OrgScoped`, `make_engine`, `make_sessionmaker`), models.py (Org, Project, User, Role, RolePermission, UserRole, ProjectMember, Parameter, Party, CostCode, Location, WorkItem, AuditLog), audit.py (`acting_as`, otomatik denetim), seed.py (`seed`), migrations/ (0001)
- Sonraki adımın kullanacağı: modül tabloları `OrgScoped` + `<modül>_` önekiyle, aynı Alembic zincirine (env.py'de modül modellerini import etmek gerekecek: 04 manifestten keşif)
- Çalıştır: bash scripts/setup.sh && uv run buildowl migrate && uv run buildowl seed && uv run pytest -q
- Karar: D-025..D-030
- Açık/sorun: GitHub Actions işleri başlamıyor (hesap ödemesi/harcama sınırı; kullanıcı Billing ayarını düzeltmeli), testler yerelde yeşil; alembic.ini yolu repo köküne göre (paketleme Faz 4); izinler roller tohumda boş, 04'te manifestlerden dolacak

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
