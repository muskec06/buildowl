# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** yok — PROJECT.md bölüm 12'deki fazlar ve Faz 13 (pilot öncesi sağlamlaştırma) tamam. Pilot kurulum ve gerçek sağlayıcılar kullanıcı bilgisi bekliyor (HATIRLAT: repo Actions için geçici olarak public, iş bitince private yapılacak; mağaza hesapları veya firma içi dağıtım, uygulama kimliği, Firebase/APNs, Android imza anahtarı; gerçek kimlik sağlayıcı, SMTP sunucusu ve gönderen adresi; pilot sunucu/alan adı, onay limitleri, uzak yedek hedefi; vitrin onayı D-085; Claude API anahtarı ortam değişkeni (BUILDOWL_ANTHROPIC_API_KEY/_MODEL) + api.anthropic.com ağ izni; Claude API aylık harcama sınırı (kullanıcı isteği: en son hatırlat)). Yeni iş gelince adım dosyası docs/steps/ altına yazılıp tabloya eklenir.
**Rapor sayacı:** 0/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-22-faz-13-faz-sonu.md
**Tamamlanan fazlar:** Faz 0, Faz 1, Faz 2, Faz 3, Faz 4 (2026-12-09), Faz 5 (2026-12-11), Faz 6 (2026-12-11), Faz 7 (2026-12-11), Faz 8 (2026-12-12), Faz 9 (2026-12-12), Faz 10 (2026-12-13), Faz 11 (2026-12-13), Faz 12 (2026-12-14), Faz 13 (2026-12-22)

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

## Devir notları (son 3)

### 02-kalan-yarislar — tamam (92bb71f)
- Ne var: core/documents.py `lock_entities`; contract/finance/procurement üst belge kilitleri; calc/closeout.py `retention_balance` (hiç çalışmayan teminat vetosu düzeldi); Caddyfile CSP + vite preview aynı politika; e2e/csp-guard.mjs; `POST /notifications/devices/remove`; CI'da web imajı denemesi; tests/integration/test_races.py (`World.race`); `committed_url` fikstürü
- Sonraki adımın kullanacağı: başka belgeye bağlı kural yazan her servis önce `lock_document` / `lock_entities` çağırır (sıra: ödeme → hakediş → sözleşme)
- Çalıştır: uv run pytest -q tests/integration/test_races.py
- Karar: D-143
- Açık/sorun: CSP Capacitor kabuğunda ve S3 yönlendirmesinde denenmedi (cihaz ve S3 yok)

### 01-tutarlilik — tamam (ba7f383)
- Ne var: core/api/deps.py (`SessionDep` scope=function: commit yanıttan önce); core/documents.py (`lock`, `lock_document`); core/audit.py (`delete_rows`); core/backup.py (`_dump`: tek anlık görüntü); core/push.py denetim ve `prune`; compose yedek yeniden denemesi; upgrade.sh `ops`; tests/db/test_consistency.py
- Sonraki adımın kullanacağı: `documents.lock_document(session, ctx, DOC, gövde)`; `audit.delete_rows(session, select(...))`; `world` fikstürü (commit edilen veritabanı)
- Çalıştır: uv run pytest -q tests/db/test_consistency.py
- Karar: D-142
- Açık/sorun: üst belge ↔ bağlı kayıt yarışları ve CSP 02'de; GitHub CI 2026-12-22'ye dek ödeme sorunu yüzünden hiç çalışmamıştı (87 çalıştırma); pnpm sürümü, PostgreSQL 16 istemcisi ve e2e adresi düzeltildi, ilk yeşil çalıştırma 51016679828. Her push sonrası CI sonucuna bakılır; repo private olunca ödeme sorunu çözülmezse CI yine durur

### 03-magaza-dagitimi — tamam (1697124)
- Ne var: apps/mobile/scripts/native.mjs (`appVersion`, `patchAndroid`, `patchIos`, `androidReleaseArgs`, `stampVersions`), release-android.mjs (`pnpm release:android`), store/listing.json + privacy.md, test/native+store; .github/workflows/mobile-release.yml (elle); docs/MOBIL.md sürüm/imza/dağıtım/kontrol listesi; sürüm notu şablonu mobil bölümü; Faz 12 raporu
- Sonraki adımın kullanacağı: docs/MOBIL.md "Yayın kontrol listesi"; `BUILDOWL_ANDROID_*`, `BUILDOWL_MOBILE_BUILD`
- Çalıştır: cd apps/mobile && pnpm test
- Karar: D-141; değişmiş 3 karar decisions-archive'a taşındı; Faz 12 ve plan kapandı
- Açık/sorun: imzalı derleme denenmedi (SDK/macOS yok); gerçek FCM/APNs ve mağaza hesapları bekliyor

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
