# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** pilot kurulum (kullanıcı bilgisi bekliyor). Faz 0–21 tamam. Kullanıcı kararı (2026-12-22): denemeler yerelde veya GitHub Actions'ta yapılır, sunucu vb. en son istenir. Pilot kurulum ve gerçek sağlayıcılar kullanıcı bilgisi bekliyor (HATIRLAT: repo Actions için geçici olarak public, iş bitince private yapılacak; mağaza hesapları veya firma içi dağıtım, uygulama kimliği, Firebase/APNs, Android imza anahtarı; gerçek kimlik sağlayıcı, SMTP sunucusu ve gönderen adresi; pilot sunucu/alan adı, onay limitleri, uzak yedek hedefi; vitrin onayı D-085 (/vitrin); firma logosu; Claude API anahtarı ortam değişkeni (BUILDOWL_ANTHROPIC_API_KEY/_MODEL) + api.anthropic.com ağ izni; Claude API aylık harcama sınırı (kullanıcı isteği: en son hatırlat)). Yeni iş gelince adım dosyası docs/steps/ altına yazılıp tabloya eklenir.
**Rapor sayacı:** 0/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-23-faz-21-faz-sonu.md
**Tamamlanan fazlar:** Faz 0, Faz 1, Faz 2, Faz 3, Faz 4 (2026-12-09), Faz 5 (2026-12-11), Faz 6 (2026-12-11), Faz 7 (2026-12-11), Faz 8 (2026-12-12), Faz 9 (2026-12-12), Faz 10 (2026-12-13), Faz 11 (2026-12-13), Faz 12 (2026-12-14), Faz 13 (2026-12-22), Faz 14 (2026-12-22), Faz 15 (2026-12-22), Faz 16 (2026-12-22), Faz 17 (2026-12-22), Faz 18 (2026-12-22), Faz 19 (2026-12-22), Faz 20 (2026-12-22), Faz 21 (2026-12-23)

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
| 21 | Pilot öncesi eksikler | 5 | tamam |

## Devir notları (son 3)

### 05-denetim-ve-kurtarma — tamam (8721e79)
- Ne var: `core/audit_log.py` (`entries`, `audit_xlsx`), `/admin/audit`, `/audit/types`, `/audit.xlsx`, web `/admin/audit`; `core/auth/second_factor.py` (`verify`, `new_codes`, `turn_off`), göç 0034 (`core_recovery_code`, denetim dizinleri); `scripts/audit_packages.py` + `accepted_vulnerabilities.toml`, `packages` iş akışı
- Sonraki adımın kullanacağı: yeni tablo eklenince `audit.entity.<tablo>` metni sunucu ve web kataloglarına (test denetler); bir kez gösterilen pencere için `Dialog dismissible={false}`
- Çalıştır: uv run python scripts/audit_packages.py
- Karar: D-174, D-175, D-176
- Açık/sorun: pillow istisnası 2027-03-31'de yeniden bakılacak; Excel en yeni 20.000 kaydı alır

### 04-arama-ve-projeler — tamam (4a73c7e)
- Ne var: `core/search.py` (`search`, `Hit`, `fold`, `matches`, `readable`), `core/overview.py` (`Metric`, `money`), `/shell/search`, `/shell/projects/{id}/overview`; sağlayıcılar contract, finance, supplier, cost, schedule; web `CommandPalette` + `app/projects/ProjectsOverview.tsx`
- Sonraki adımın kullanacağı: yok
- Çalıştır: uv run pytest -q tests/db/test_search.py tests/integration/test_projects_overview.py
- Karar: D-173
- Açık/sorun: yok

### 03-onay-vekaleti — tamam (e743e5f)
- Ne var: `core/delegations.py` (`create`, `end`, `delegators`, `deputies`), göç 0033 (`core_approval_delegation`, `core_approval_step.on_behalf_of`), `approvals.principals/decider`, `/approvals/delegations`, `/approvals/people`; web `/approvals/deputies`; bildirim `approval.delegated`
- Sonraki adımın kullanacağı: `approvals.pending_for_user` artık üçlü döner (belge, adım, kimin adına)
- Çalıştır: bash scripts/e2e.sh apps/web/e2e/deputies.e2e.mjs
- Karar: D-172
- Açık/sorun: `/approvals/people` açık hesapların adını kuruluştaki herkese gösterir (vekil seçmek için)

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
