# Faz 19 — devir notu arşivi

### 05-yazdirma — tamam (9afc11d)
- Ne var: design `PrintSheet`/`PrintFields`/`PrintTable`, `app/document/PrintButton.tsx`, `GET /api/v1/documents/{id}/printout` (kuruluş, proje, hazırlayan, onaylayan adları); hakediş, sipariş, ödeme ekranında "Yazdır"
- Sonraki adımın kullanacağı: başka belgeye baskı için `DocumentHeader`'a `printout={{ heading, partyId, role, content }}` verilir
- Çalıştır: bash scripts/e2e.sh apps/web/e2e/contract.e2e.mjs
- Karar: D-163
- Açık/sorun: telefon uygulamasında yazdırma penceresi yok, düğme orada görünmez; firma logosu gelince başlığa eklenecek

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

### 01-kullanicilar-projeler — tamam (ce1bb37)
- Ne var: `core/accounts.py`, `core/projects.py`, `/api/v1/admin/users|roles|projects`; web `app/admin` (`AdminLayout`, `Users`, `UserDialog`, `Projects`)
- Sonraki adımın kullanacağı: yeni yönetim bölümü `ADMIN_SECTIONS`'a eklenir; `useProject().canOrg` kuruluş düzeyindeki izin
- Çalıştır: bash scripts/e2e.sh apps/web/e2e/admin.e2e.mjs
- Karar: D-155, D-156
- Açık/sorun: yöneticinin verdiği parola ilk girişte değiştirilmiyor (02)


## Faz 19 — Yönetim ekranları (sunucusuz yapılabilecekler, kullanıcı isteği 2026-12-22)

| Adım | Durum |
| --- | --- |
| 01-kullanicilar-projeler | tamam |
| 02-hesabim | tamam |
| 03-ayarlar | tamam |
| 04-excel-odemeleri | tamam |
| 05-yazdirma | tamam |
