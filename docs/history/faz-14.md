# Faz 14 — devir notu arşivi

| Adım | Durum |
| --- | --- |
| 01-kurulum-provasi | tamam |
| 02-android-provasi | tamam |

### 02-android-provasi — tamam (b00d400)
- Ne var: .github/workflows/mobile-devices.yml (emulator, package), ios.yml (elle); apps/mobile/e2e/android.e2e.mjs; native.mjs `androidRelease`, `buildTools` (kendi imzalama, SHA-256, parola komut satırında değil); config.mjs `ssoHosts` (`BUILDOWL_MOBILE_SSO_HOSTS`); e2e.sh test dosyası argümanı ve `E2E_OIDC_HOST`
- Sonraki adımın kullanacağı: `bash scripts/e2e.sh <test.mjs>`; yeni cihaz denemesi android.e2e.mjs'e eklenir
- Çalıştır: Actions → mobile-devices
- Karar: D-145
- Açık/sorun: gerçek FCM/APNs, kamera ve gerçek telefon denenmedi; iOS derlemesi henüz doğrulanmadı (GitHub'da macOS makinesi bulunamadı; Actions → ios)

### 01-kurulum-provasi — tamam (b00d400)
- Ne var: scripts/rehearsal/run.sh `local|s3` (Keycloak, Mailpit, VersityGW, override.yml, browser.mjs); .github/workflows/rehearsal.yml; compose.yml AWS_* değişkenleri; storage.py SigV4 ve `exists` (yalnız 404 = yok); ops.py depo yoklaması; install/upgrade `compose.override.yml` okur
- Sonraki adımın kullanacağı: `use "$OLD"; server <compose komutu>`; docs/KURULUM.md "Dosya deposu (S3)", "Firma içi sertifika"
- Çalıştır: Actions → rehearsal (elle) veya boş bir Docker makinesinde betik
- Karar: D-144
- Açık/sorun: Let's Encrypt sertifikası alan adı ister, denenmedi
