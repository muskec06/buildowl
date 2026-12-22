# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** yok — PROJECT.md bölüm 12'deki fazlar, Faz 13 (sağlamlaştırma) ve Faz 14 (sunucusuz prova) tamam. Kullanıcı kararı (2026-12-22): denemeler yerelde veya GitHub Actions'ta yapılır, sunucu vb. en son istenir. Pilot kurulum ve gerçek sağlayıcılar kullanıcı bilgisi bekliyor (HATIRLAT: repo Actions için geçici olarak public, iş bitince private yapılacak; mağaza hesapları veya firma içi dağıtım, uygulama kimliği, Firebase/APNs, Android imza anahtarı; gerçek kimlik sağlayıcı, SMTP sunucusu ve gönderen adresi; pilot sunucu/alan adı, onay limitleri, uzak yedek hedefi; vitrin onayı D-085; Claude API anahtarı ortam değişkeni (BUILDOWL_ANTHROPIC_API_KEY/_MODEL) + api.anthropic.com ağ izni; Claude API aylık harcama sınırı (kullanıcı isteği: en son hatırlat)). Yeni iş gelince adım dosyası docs/steps/ altına yazılıp tabloya eklenir.
**Rapor sayacı:** 0/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-22-faz-14-faz-sonu.md
**Tamamlanan fazlar:** Faz 0, Faz 1, Faz 2, Faz 3, Faz 4 (2026-12-09), Faz 5 (2026-12-11), Faz 6 (2026-12-11), Faz 7 (2026-12-11), Faz 8 (2026-12-12), Faz 9 (2026-12-12), Faz 10 (2026-12-13), Faz 11 (2026-12-13), Faz 12 (2026-12-14), Faz 13 (2026-12-22), Faz 14 (2026-12-22)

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

## Devir notları (son 3)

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

### 02-kalan-yarislar — tamam (92bb71f)
- Ne var: core/documents.py `lock_entities`; contract/finance/procurement üst belge kilitleri; calc/closeout.py `retention_balance` (hiç çalışmayan teminat vetosu düzeldi); Caddyfile CSP + vite preview aynı politika; e2e/csp-guard.mjs; `POST /notifications/devices/remove`; CI'da web imajı denemesi; tests/integration/test_races.py (`World.race`); `committed_url` fikstürü
- Sonraki adımın kullanacağı: başka belgeye bağlı kural yazan her servis önce `lock_document` / `lock_entities` çağırır (sıra: ödeme → hakediş → sözleşme)
- Çalıştır: uv run pytest -q tests/integration/test_races.py
- Karar: D-143
- Açık/sorun: CSP Capacitor kabuğunda ve S3 yönlendirmesinde denenmedi (cihaz ve S3 yok)

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
