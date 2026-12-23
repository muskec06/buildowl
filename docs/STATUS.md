# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-21/02-butce-uyarisi. Faz 0–20 tamam. Kullanıcı kararı (2026-12-22): denemeler yerelde veya GitHub Actions'ta yapılır, sunucu vb. en son istenir. Pilot kurulum ve gerçek sağlayıcılar kullanıcı bilgisi bekliyor (HATIRLAT: repo Actions için geçici olarak public, iş bitince private yapılacak; mağaza hesapları veya firma içi dağıtım, uygulama kimliği, Firebase/APNs, Android imza anahtarı; gerçek kimlik sağlayıcı, SMTP sunucusu ve gönderen adresi; pilot sunucu/alan adı, onay limitleri, uzak yedek hedefi; vitrin onayı D-085 (/vitrin); firma logosu; Claude API anahtarı ortam değişkeni (BUILDOWL_ANTHROPIC_API_KEY/_MODEL) + api.anthropic.com ağ izni; Claude API aylık harcama sınırı (kullanıcı isteği: en son hatırlat)). Yeni iş gelince adım dosyası docs/steps/ altına yazılıp tabloya eklenir.
**Rapor sayacı:** 1/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-22-faz-20-faz-sonu.md
**Tamamlanan fazlar:** Faz 0, Faz 1, Faz 2, Faz 3, Faz 4 (2026-12-09), Faz 5 (2026-12-11), Faz 6 (2026-12-11), Faz 7 (2026-12-11), Faz 8 (2026-12-12), Faz 9 (2026-12-12), Faz 10 (2026-12-13), Faz 11 (2026-12-13), Faz 12 (2026-12-14), Faz 13 (2026-12-22), Faz 14 (2026-12-22), Faz 15 (2026-12-22), Faz 16 (2026-12-22), Faz 17 (2026-12-22), Faz 18 (2026-12-22), Faz 19 (2026-12-22), Faz 20 (2026-12-22)

## Fazlar

| Faz | Ad | Adım | Durum |
| --- | --- | --- | --- |
| 0 | Temel | 6 | tamam |
| 1 | Platform | 5 | tamam |
| 2 | Contract API | 3 | tamam |
| 3 | Web temel | 11 | tamam |
| 4 | Pilot kurulum | 3 | tamam |
| 5 | Finance | 6 | tamam |
| 6 | Procurement + Supplier | 9 | tamam |
| 7 | Cost | 5 | tamam |
| 8 | Site + mobil | 5 | tamam |
| 9 | Schedule + Contract+ | 9 | tamam |
| 10 | Ops+ | 5 | tamam |
| 11 | Assistant | 8 | tamam |
| 12 | Mobil paket | 3 | tamam |
| 13 | Sağlamlaştırma | 2 | tamam |
| 14 | Sunucusuz prova | 2 | tamam |
| 15 | Büyük veri | 1 | tamam |
| 16 | Erişim ve yük | 3 | tamam |
| 17 | Arayüz kalitesi | 3 | tamam |
| 18 | Telefon ve uzun liste | 2 | tamam |
| 19 | Yönetim ekranları | 5 | tamam |
| 20 | Günlük kullanım ve ürünleşme | 4 | tamam |
| 21 | Pilot öncesi eksikler | 5 | bekliyor |

## Faz 21 — Pilot öncesi eksikler (kullanıcı isteği 2026-12-23)

| Adım | Durum |
| --- | --- |
| 01-hatirlatmalar | tamam |
| 02-butce-uyarisi | bekliyor |
| 03-onay-vekaleti | bekliyor |
| 04-arama-ve-projeler | bekliyor |
| 05-denetim-ve-kurtarma | bekliyor |

## Devir notları (son 3)

### 01-hatirlatmalar — tamam (35128c5)
- Ne var: `core/reminders.py` (`Due`, `lead_days`, `run`), göç 0032 (`core_reminder`), `buildowl remind [--any-hour]`, `ops` servisi saatte bir çalıştırır; sağlayıcılar: `finance/cheques.due`, `contract/reminders.due`, `supplier/reminders.due`, `procurement/service.due`
- Sonraki adımın kullanacağı: yeni tarih için `Provider("core.due", ...)` (docs/MODULE_GUIDE.md 4e)
- Çalıştır: uv run pytest -q tests/db/test_reminders.py
- Karar: D-170
- Açık/sorun: ilk çalıştırma geçmişte kalmış bütün tarihleri tek bildirimde toplar; hatırlatma yazma izni olana gider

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

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
