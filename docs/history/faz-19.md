# Faz 19 — devir notu arşivi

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

