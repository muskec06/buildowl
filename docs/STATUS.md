# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-3/07b-liste-disa-aktarma (vitrin onayı bekleniyor, D-085)
**Rapor sayacı:** 2/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-09-faz-3-ara-2.md
**Tamamlanan fazlar:** Faz 0, Faz 1, Faz 2 (2026-12-09)

## Fazlar

| Faz | Ad | Adım | Durum |
| --- | --- | --- | --- |
| 0 | Temel | 6 | tamam |
| 1 | Platform | 5 | tamam |
| 2 | Contract API | 3 | tamam |
| 3 | Web temel | 7 | aktif |
| 4 | Pilot kurulum | 3 | bekliyor |
| 5 | Finance | 4 | bekliyor |
| 6 | Procurement + Supplier | 5 | bekliyor |
| 7 | Cost | 4 | bekliyor |
| 8 | Site + mobil | 5 | bekliyor |
| 9 | Schedule + Contract+ | 5 | bekliyor |
| 10 | Ops+ | 3 | bekliyor |
| 11 | Assistant | 4 | bekliyor |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 3 — Web temel

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-tasarim-sistemi | steps/faz-3/01-tasarim-sistemi.md | tamam (onay bekliyor) |
| 02-kabuk | steps/faz-3/02-kabuk.md | tamam |
| 03a-liste-altyapisi | steps/faz-3/03a-liste-altyapisi.md | tamam |
| 03b-form-belge-basligi | steps/faz-3/03b-form-belge-basligi.md | tamam |
| 04a-sozlesme-liste-ayrinti | steps/faz-3/04a-sozlesme-liste-ayrinti.md | tamam |
| 04b-sozlesme-formu | steps/faz-3/04b-sozlesme-formu.md | tamam |
| 05a-hakedis-formu | steps/faz-3/05a-hakedis-formu.md | tamam |
| 05b-hakedis-listesi-onay-kutusu | steps/faz-3/05b-hakedis-listesi-onay-kutusu.md | tamam |
| 06-ozet-panosu | steps/faz-3/06-ozet-panosu.md | tamam |
| 07a-takip-listesi-raporu | steps/faz-3/07a-takip-listesi-raporu.md | tamam |
| 07b-liste-disa-aktarma | steps/faz-3/07b-liste-disa-aktarma.md | bekliyor |

## Devir notları (son 3)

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

### 05b-hakedis-listesi-onay-kutusu — tamam (38b2f4b)
- Ne var: web `ClaimList` (`/contract/claims`, dönem + durum süzgeci, kayıtlı görünüm), app/approvals `ApprovalsInbox` (`/approvals`, onay/ret iletişim kutusu), hooks `usePendingApprovals`, `ContextPanel` ek yükleme; menüde en uzun eşleşme vurgusu; çekirdek `DocumentType.web_path` → kabuk, bekleyenlerde `actions`; contract `ClaimOut.contract_number/party_id`, `get_claim_with_contract`, menü "Hakedişler"
- Sonraki adımın kullanacağı: özet uçları `/contract/summary`, `/summary/monthly`, `/warnings`; `useProject().current`; ECharts henüz kurulu değil
- Çalıştır: bash scripts/e2e.sh (19 kontrol)
- Karar: D-096
- Açık/sorun: vitrin onayı; firma yönetimi ekranı yok; e2e CI'da değil

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
