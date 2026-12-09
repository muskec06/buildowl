# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-4/01-kurulum-paketi (sunucu/alan adı/SMTP/onay limitleri sorulacak; vitrin onayı bekleniyor, D-085)
**Rapor sayacı:** 0/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-09-faz-3-faz-sonu.md
**Tamamlanan fazlar:** Faz 0, Faz 1, Faz 2, Faz 3 (2026-12-09)

## Fazlar

| Faz | Ad | Adım | Durum |
| --- | --- | --- | --- |
| 0 | Temel | 6 | tamam |
| 1 | Platform | 5 | tamam |
| 2 | Contract API | 3 | tamam |
| 3 | Web temel | 11 | tamam |
| 4 | Pilot kurulum | 3 | aktif |
| 5 | Finance | 4 | bekliyor |
| 6 | Procurement + Supplier | 5 | bekliyor |
| 7 | Cost | 4 | bekliyor |
| 8 | Site + mobil | 5 | bekliyor |
| 9 | Schedule + Contract+ | 5 | bekliyor |
| 10 | Ops+ | 3 | bekliyor |
| 11 | Assistant | 4 | bekliyor |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 4 — Pilot kurulum

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-kurulum-paketi | steps/faz-4/01-kurulum-paketi.md | bekliyor |
| 02-yedek-geri-yukleme | steps/faz-4/02-yedek-geri-yukleme.md | bekliyor |
| 03-yukseltme | steps/faz-4/03-yukseltme.md | bekliyor |

## Devir notları (son 3)

### 07b-liste-disa-aktarma — tamam (d38f85d)
- Ne var: core `xlsx.py` (`Column`, `apply_view`, `write_table`, `select_columns`, `ExportTooLarge`), sunucu i18n modül kataloğu birleştirme (`<paket>/i18n/<dil>.json`); contract `list_export.py`, uçlar `/api/v1/contract/export/contracts.xlsx`, `/export/claims.xlsx` (süzgeçler + `columns`, `sort`, `q`, `lang`); web `DataTable.exportHref`, `app/list/exportUrl`; Faz 4 adım dosyaları, faz raporu
- Sonraki adımın kullanacağı: `buildowl api`, `migrate`, `seed`, `create-user`; `scripts/e2e.sh` (CI'ya taşınacak); `/api/v1/health`
- Çalıştır: bash scripts/e2e.sh (31 kontrol)
- Karar: D-099
- Açık/sorun: vitrin onayı; firma (taraf) yönetim ekranı yok; e2e CI'da değil

### 07a-takip-listesi-raporu — tamam (32af580)
- Ne var: modules/contract `xlsx_export.py` (`build_report`, `Col`, `CONTRACT_COLS`/`CLAIM_COLS`/`SUMMARY_COLS`), uç `GET /api/v1/contract/report.xlsx`; `summary.load_project` (sözleşme + hakedişler + özet), `resolve_today`, `names`; tasarım `DownloadLink`; Toplamlar kutucuğunda "Takip listesi (Excel)"
- Sonraki adımın kullanacağı: `Col` + `_sheet` kalıbı (çekirdek tablo yazıcısına taşınabilir); liste süzgeçleri `ContractFilter`/`ClaimFilter`
- Çalıştır: uv run pytest -q buildowl/modules/contract/tests/test_xlsx_export.py (v2 gidiş-dönüş `slow`)
- Karar: D-098
- Açık/sorun: vitrin onayı

### 06-ozet-panosu — tamam (5d2edbd)
- Ne var: çekirdek `DashboardWidget(order, size, roles)` + kabuk `widgets` (`default` rol bazlı); contract manifesti 4 parça; web `app/dashboard/Dashboard` (`/`, taban + hesap tarihi, "Pano düzeni"), `modules/contract/widgets.tsx` (Totals, Monthly, ByUnit, Warnings), tasarım `Chart` (ECharts tembel, tablo görünümü), `Stat`, `Checkbox`, `formatMonth`, `todayIso`, `chart1/chart2` belirteçleri
- Sonraki adımın kullanacağı: `/contract/summary` (`group_by`), `ClaimList`/`ContractList` süzgeç durumu (`TableViewState.params`)
- Çalıştır: bash scripts/e2e.sh (3 senaryo, 29 kontrol)
- Karar: D-097
- Açık/sorun: vitrin onayı; e2e'deki hakediş gönderim yarışı düzeltildi (yanıt beklenir)

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
