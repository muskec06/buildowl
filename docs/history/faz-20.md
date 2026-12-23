# Faz 20 — devir notu arşivi

## Faz 20 — Günlük kullanım ve ürünleşme (sunucusuz yapılabilecekler, kullanıcı isteği 2026-12-22)

| Adım | Durum |
| --- | --- |
| 01-odeme-ve-teklif | tamam |
| 02-excel-aktarimlari | tamam |
| 03-guvenlik-erisilebilirlik | tamam |
| 04-kilavuz-ve-demo | tamam |

### 04-kilavuz-ve-demo — tamam (cea19f0)
- Ne var: docs/KILAVUZ.md (ekran adları `tests/core/test_guide.py` ile denetlenir); `buildowl/demo.py` (`load`, `NotEmpty`), `buildowl demo [--org]`; ekran taramasında axe bulgusu ekran durulunca yeniden denetlenir
- Sonraki adımın kullanacağı: yeni ekran eklenince `demo.py`'ye kayıt, `tests/db/test_demo.py` yol listesine uç
- Çalıştır: uv run buildowl demo   (boş veritabanı, `migrate` sonrası)
- Karar: D-169
- Açık/sorun: demo geri alınmaz, gerçek kuruluşa yüklenmez; bütçe ile sözleşme aynı gider türünde olmalı (rapor)

### 03-guvenlik-erisilebilirlik — tamam (7a7bf18)
- Ne var: `core/auth/secretbox.py` (`seal`, `unseal`), `totp.verify_stored`, göç 0031 (eski sırlar şifrelenir, geri alınabilir); `core/antivirus.py` (`scan`, `available`), sistem durumu `scanner_down`, compose profili `clamav`; `volume.screens.mjs` içinde axe (giriş + bütün ekranlar, masaüstü açık, telefon koyu tema)
- Sonraki adımın kullanacağı: saklanacak yeni sırlar için `secretbox.seal(sır, amaç)`
- Çalıştır: bash scripts/screens.sh   (önce scripts/volume.py)
- Karar: D-167, D-168
- Açık/sorun: axe bulguları düzeltildi (koyu temada kırmızı zemin yazısı, düğme adları, metin içi bağlantı, klavyeyle kayan tablo); gerçek clamd ile yerelde denendi, imzaların inmesi denenmedi

### 02-excel-aktarimlari — tamam (9c47201)
- Ne var: `core/list_export.py` (`Spec`, `list_xlsx`, `arrange`), modüllerde `list_export.py`: ödeme, çek, talep, sipariş, bütçe, gider, firma, günlük rapor, eksik iş, kullanıcı listeleri Excel'e çıkar; `cost/xlsx_import.py` (`read_budget`), `cost/BudgetImport.tsx` (önizleme, alınamayan satırlar)
- Sonraki adımın kullanacağı: yeni liste için docs/MODULE_GUIDE.md 4d
- Çalıştır: bash scripts/e2e.sh apps/web/e2e/cost.e2e.mjs
- Karar: D-165, D-166
- Açık/sorun: fotoğraf galerisi ve iş programı tablo değil, dışa aktarılmaz

### 01-odeme-ve-teklif — tamam (5d62a17)
- Ne var: `calc/cashflow.py` (`CashSource`, `split_item`), nakit akışı API/Excel/pano kutusunda hakediş, avans, teminat, sipariş, gider, dağıtılmamış satırları; `procurement/Quotes.tsx` teklif düzenleme (kalem başına KDV, not), karşılaştırmada `ordered`
- Sonraki adımın kullanacağı: —
- Çalıştır: bash scripts/e2e.sh apps/web/e2e/contract.e2e.mjs apps/web/e2e/finance.e2e.mjs apps/web/e2e/procurement.e2e.mjs
- Karar: D-164
- Açık/sorun: tutar izni olmayan kullanıcıda düzenleme düğmesi görünmez (form fiyatları silerdi)

