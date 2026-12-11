# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-6/01-tedarikci-karti (pilot kurulum için kullanıcıdan bekleniyor: sunucu/alan adı, SMTP, pilot onay limitleri, uzak yedek hedefi; vitrin onayı D-085)
**Rapor sayacı:** 0/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-11-faz-5-faz-sonu.md
**Tamamlanan fazlar:** Faz 0, Faz 1, Faz 2, Faz 3, Faz 4 (2026-12-09), Faz 5 (2026-12-11)

## Fazlar

| Faz | Ad | Adım | Durum |
| --- | --- | --- | --- |
| 0 | Temel | 6 | tamam |
| 1 | Platform | 5 | tamam |
| 2 | Contract API | 3 | tamam |
| 3 | Web temel | 11 | tamam |
| 4 | Pilot kurulum | 3 | tamam |
| 5 | Finance | 6 | tamam |
| 6 | Procurement + Supplier | 5 | aktif |
| 7 | Cost | 4 | bekliyor |
| 8 | Site + mobil | 5 | bekliyor |
| 9 | Schedule + Contract+ | 5 | bekliyor |
| 10 | Ops+ | 3 | bekliyor |
| 11 | Assistant | 4 | bekliyor |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 6 — Procurement + Supplier

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-tedarikci-karti | steps/faz-6/01-tedarikci-karti.md | bekliyor |
| 02-talep-teklif | steps/faz-6/02-talep-teklif.md | bekliyor |
| 03-siparis-teslim | steps/faz-6/03-siparis-teslim.md | bekliyor |
| 04-ekranlar | steps/faz-6/04-ekranlar.md | bekliyor |
| 05-tedarikci-degerlendirme | steps/faz-6/05-tedarikci-degerlendirme.md | bekliyor |

## Devir notları (son 3)

### 04c-uctan-uca-kapanis — tamam (ac89771)
- Ne var: `apps/web/e2e/finance.e2e.mjs` (ödeme → dağıtım aşımı engeli → onaya gönder → başka kullanıcı onaylar → sözleşme ayrıntısında ödeme ve "Hakediş ödemeleri"; alınan çek → vadesi geçti → ödendi); Faz 5 raporu; Faz 6 adım dosyaları (`docs/steps/faz-6/`)
- Sonraki adımın kullanacağı: MODULE_GUIDE + `new-module`; sağlayıcı kalıbı (D-103), web yuvası (D-107), `tests/integration/conftest.py`
- Çalıştır: bash scripts/e2e.sh
- Açık/sorun: e2e dosyaları alfabetik sırayla birbirine bağlı (contract → dashboard → finance)

### 04b-cek-ekranlari — tamam (290187f)
- Ne var: web finance `ChequeList` (yön/durum/vade/vadesi geçen süzgeci), `ChequeForm.NewCheque` (+ `useChequePayments`), `ChequeDetail` (durum geçmişi, sonraki durum düğmeleri, ciroda alan firma + ödeme), `parts.ChequeStatusBadge`, `sections.ContractPayments`; `app/slots.tsx` (`Slot`, `SectionProps`) + `MODULE_SECTIONS`; sözleşme ayrıntısında `<Slot name="contract.detail">`; API ödeme listesine `contract_id` süzgeci; menü "Çekler"
- Sonraki adımın kullanacağı: rotalar `/finance`, `/finance/payments/:id`, `/finance/cheques[/new|/:id]`; `finance.test.tsx` fetch kalıbı
- Çalıştır: cd apps/web && pnpm test -- finance
- Karar: D-107
- Açık/sorun: çek formunda firma seçimi (Radix Select) vitest'te seçilemiyor → kayıt akışı e2e'de (04c); 04b ikiye bölündü, e2e + faz kapanışı 04c

### 04a-odeme-ekranlari — tamam (9a370c5)
- Ne var: web `modules/finance` (`PaymentList`, `PaymentForm` → `NewPayment`/`PaymentEdit` dağıtım tablosu + "Kalanı yaz", `PaymentDetail`, `widgets.CashFlow`, `parts.targetLabel`), menü `/finance`; API `GET /api/v1/finance/targets` (contract sağlayıcısı `finance.open_targets`), dağıtım çıktısında sözleşme no/dönem/hakediş no; design `sumMoney`
- Sonraki adımın kullanacağı: `MODULE_SCREENS.finance` + `routes.tsx` (çek rotaları eklenecek), `parts.tsx`, `finance.test.tsx` fetch kalıbı
- Çalıştır: cd apps/web && pnpm test -- finance
- Karar: D-106
- Açık/sorun: Excel ödeme aktarımı hâlâ kararsız; e2e 04c'de

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
