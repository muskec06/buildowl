

### 04b-sozlesme-formu — tamam (3a9d4e6)
- Ne var: modules/contract/ContractForm (`mode` create/edit/correct; `fromContract`, `toBody`, `changed`), rotalar `/contract/new`, `/:id/edit`, `/:id/correct`; `DocumentHeader.onCorrectPage` + görünümde `direct`; format `shiftDecimal`; `MoneyInput.minPlaces`; `useForm.serverPrefix`; `useProject().can`; kabuk `permissions` (org + proje); e2e/contract.e2e.mjs
- Sonraki adımın kullanacağı: hakediş formu aynı kalıp (useForm + MoneyInput + `changed` diff); önizleme ucu `/contracts/{id}/claims/preview`
- Çalıştır: bash scripts/e2e.sh (2 senaryo, 12 kontrol)
- Karar: D-094
- Açık/sorun: taraf (firma) yönetim ekranı yok — e2e firmayı SQL ile ekliyor; vitrin onayı

### 05a-hakedis-formu — tamam (168849f)
- Ne var: modules/contract `ClaimForm` (`NewClaim`, `ClaimEdit` edit/correct; canlı önizleme `useDebounced` + `/claims/preview`), `ClaimDetail`, `claimParts` (`ClaimBreakdown`, `Warnings`, `warningKey`); rotalar `/contract/:id/claims/new`, `/contract/claims/:claimId[/edit|/correct]`; `app/form/diff.ts` `changedFields`; sözleşme ayrıntısında "Hakediş ekle" + satırdan ayrıntı
- Sonraki adımın kullanacağı: hakediş satırı → `/contract/claims/{id}`; `ClaimBreakdown` (data-calc öznitelikleri); onay iletişim kutusu `DocumentHeaderView` mantığı
- Çalıştır: bash scripts/e2e.sh (sözleşme + hakediş akışı, 16 kontrol)
- Karar: D-095
- Açık/sorun: vitrin onayı; firma yönetimi ekranı yok

### 05b-hakedis-listesi-onay-kutusu — tamam (38b2f4b)
- Ne var: web `ClaimList` (`/contract/claims`, dönem + durum süzgeci, kayıtlı görünüm), app/approvals `ApprovalsInbox` (`/approvals`, onay/ret iletişim kutusu), hooks `usePendingApprovals`, `ContextPanel` ek yükleme; menüde en uzun eşleşme vurgusu; çekirdek `DocumentType.web_path` → kabuk, bekleyenlerde `actions`; contract `ClaimOut.contract_number/party_id`, `get_claim_with_contract`, menü "Hakedişler"
- Sonraki adımın kullanacağı: özet uçları `/contract/summary`, `/summary/monthly`, `/warnings`; `useProject().current`; ECharts henüz kurulu değil
- Çalıştır: bash scripts/e2e.sh (19 kontrol)
- Karar: D-096
- Açık/sorun: vitrin onayı; firma yönetimi ekranı yok; e2e CI'da değil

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
| 07b-liste-disa-aktarma | steps/faz-3/07b-liste-disa-aktarma.md | tamam |

### 06-ozet-panosu — tamam (5d2edbd)
- Ne var: çekirdek `DashboardWidget(order, size, roles)` + kabuk `widgets` (`default` rol bazlı); contract manifesti 4 parça; web `app/dashboard/Dashboard` (`/`, taban + hesap tarihi, "Pano düzeni"), `modules/contract/widgets.tsx` (Totals, Monthly, ByUnit, Warnings), tasarım `Chart` (ECharts tembel, tablo görünümü), `Stat`, `Checkbox`, `formatMonth`, `todayIso`, `chart1/chart2` belirteçleri
- Sonraki adımın kullanacağı: `/contract/summary` (`group_by`), `ClaimList`/`ContractList` süzgeç durumu (`TableViewState.params`)
- Çalıştır: bash scripts/e2e.sh (3 senaryo, 29 kontrol)
- Karar: D-097
- Açık/sorun: vitrin onayı; e2e'deki hakediş gönderim yarışı düzeltildi (yanıt beklenir)

### 07a-takip-listesi-raporu — tamam (32af580)
- Ne var: modules/contract `xlsx_export.py` (`build_report`, `Col`, `CONTRACT_COLS`/`CLAIM_COLS`/`SUMMARY_COLS`), uç `GET /api/v1/contract/report.xlsx`; `summary.load_project` (sözleşme + hakedişler + özet), `resolve_today`, `names`; tasarım `DownloadLink`; Toplamlar kutucuğunda "Takip listesi (Excel)"
- Sonraki adımın kullanacağı: `Col` + `_sheet` kalıbı (çekirdek tablo yazıcısına taşınabilir); liste süzgeçleri `ContractFilter`/`ClaimFilter`
- Çalıştır: uv run pytest -q buildowl/modules/contract/tests/test_xlsx_export.py (v2 gidiş-dönüş `slow`)
- Karar: D-098
- Açık/sorun: vitrin onayı

### 07b-liste-disa-aktarma — tamam (d38f85d)
- Ne var: core `xlsx.py` (`Column`, `apply_view`, `write_table`, `select_columns`, `ExportTooLarge`), sunucu i18n modül kataloğu birleştirme (`<paket>/i18n/<dil>.json`); contract `list_export.py`, uçlar `/api/v1/contract/export/contracts.xlsx`, `/export/claims.xlsx` (süzgeçler + `columns`, `sort`, `q`, `lang`); web `DataTable.exportHref`, `app/list/exportUrl`; Faz 4 adım dosyaları, faz raporu
- Sonraki adımın kullanacağı: `buildowl api`, `migrate`, `seed`, `create-user`; `scripts/e2e.sh` (CI'ya taşınacak); `/api/v1/health`
- Çalıştır: bash scripts/e2e.sh (31 kontrol)
- Karar: D-099
- Açık/sorun: vitrin onayı; firma (taraf) yönetim ekranı yok; e2e CI'da değil
