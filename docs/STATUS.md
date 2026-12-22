# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-19/05-yazdirma. Faz 0–18 tamam. Kullanıcı kararı (2026-12-22): denemeler yerelde veya GitHub Actions'ta yapılır, sunucu vb. en son istenir. Pilot kurulum ve gerçek sağlayıcılar kullanıcı bilgisi bekliyor (HATIRLAT: repo Actions için geçici olarak public, iş bitince private yapılacak; mağaza hesapları veya firma içi dağıtım, uygulama kimliği, Firebase/APNs, Android imza anahtarı; gerçek kimlik sağlayıcı, SMTP sunucusu ve gönderen adresi; pilot sunucu/alan adı, onay limitleri, uzak yedek hedefi; vitrin onayı D-085 (/vitrin); firma logosu; Claude API anahtarı ortam değişkeni (BUILDOWL_ANTHROPIC_API_KEY/_MODEL) + api.anthropic.com ağ izni; Claude API aylık harcama sınırı (kullanıcı isteği: en son hatırlat)). Yeni iş gelince adım dosyası docs/steps/ altına yazılıp tabloya eklenir.
**Rapor sayacı:** 0/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-22-faz-19-ara.md
**Tamamlanan fazlar:** Faz 0, Faz 1, Faz 2, Faz 3, Faz 4 (2026-12-09), Faz 5 (2026-12-11), Faz 6 (2026-12-11), Faz 7 (2026-12-11), Faz 8 (2026-12-12), Faz 9 (2026-12-12), Faz 10 (2026-12-13), Faz 11 (2026-12-13), Faz 12 (2026-12-14), Faz 13 (2026-12-22), Faz 14 (2026-12-22), Faz 15 (2026-12-22), Faz 16 (2026-12-22), Faz 17 (2026-12-22), Faz 18 (2026-12-22)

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
| 19 | Yönetim ekranları | 5 | sürüyor |

## Faz 19 — Yönetim ekranları (sunucusuz yapılabilecekler, kullanıcı isteği 2026-12-22)

| Adım | Durum |
| --- | --- |
| 01-kullanicilar-projeler | tamam |
| 02-hesabim | tamam |
| 03-ayarlar | tamam |
| 04-excel-odemeleri | tamam |
| 05-yazdirma | bekliyor |

## Devir notları (son 3)

### 04-excel-odemeleri — tamam (2d8635a)
- Ne var: `core/sheets.py` (Excel hücre/başlık okuma; contract içe aktarması da kullanır), `modules/finance/xlsx_import.py` (`import_payments`), sağlayıcı `finance.project_targets`
- Sonraki adımın kullanacağı: yeni içe aktarma `core/sheets.py` `read_rows` + `Row` ile yazılır
- Çalıştır: uv run buildowl import-xlsx <dosya>.xlsx --dry-run [--undated-payments YYYY-AA-GG]
- Karar: D-162
- Açık/sorun: örnek dosyadaki ödeme satırında tarih ve ödeme şekli yok; pilotta tarih kullanıcıdan istenecek

### 03-ayarlar — tamam (222600f)
- Ne var: `core/registry.py` `Setting` (manifest `settings`), `core/settings.py` (ayar, modül, onay kuralı), `core/cost_codes.py`; web `app/admin/{Settings,CostCodes,ApprovalRules,Modules}.tsx`
- Sonraki adımın kullanacağı: yeni parametre manifeste `Setting(...)` + web `setting.<key>` ve `.hint` metni olarak eklenir; test eksik metni yakalar
- Çalıştır: bash scripts/e2e.sh apps/web/e2e/admin.e2e.mjs
- Karar: D-159, D-160, D-161
- Açık/sorun: değerlendirme ölçütleri kod olarak yazılır (özel ölçütün adı yok); sunucu provası parola yenilemeyi artık Mailpit ile dener

### 02-hesabim — tamam (f69c4e8)
- Ne var: web `/account`, `/reset-password`, `PasswordScreens`, design `QrCode`; `core/auth/recovery.py` (`request_reset`, `reset`), `core/mail.py` (`message`, `enqueue`, `active_settings`); göç 0030
- Sonraki adımın kullanacağı: 401'i "parola hatalı" sayan istek `mutationKey: KEEP_SESSION` alır; `tests/fake_smtp.py` e2e'de postayı dosyaya yazar (`E2E_MAILS`)
- Çalıştır: bash scripts/e2e.sh apps/web/e2e/account.e2e.mjs
- Karar: D-157, D-158
- Açık/sorun: gerçek SMTP ile denenmedi (kullanıcı bilgisi bekliyor); kurtarma kodu yok, telefonunu kaybeden kullanıcının doğrulamasını yönetici sıfırlar

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
