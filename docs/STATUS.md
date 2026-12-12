# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-9/01b-aktiviteler (pilot kurulum için kullanıcıdan bekleniyor: sunucu/alan adı, SMTP, pilot onay limitleri, uzak yedek hedefi; vitrin onayı D-085)
**Rapor sayacı:** 1/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** docs/reports/2026-12-12-faz-8-faz-sonu.md
**Tamamlanan fazlar:** Faz 0, Faz 1, Faz 2, Faz 3, Faz 4 (2026-12-09), Faz 5 (2026-12-11), Faz 6 (2026-12-11), Faz 7 (2026-12-11), Faz 8 (2026-12-12)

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
| 9 | Schedule + Contract+ | 5 | aktif |
| 10 | Ops+ | 3 | bekliyor |
| 11 | Assistant | 4 | bekliyor |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 9 — Schedule + Contract+

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01a-proje-yapisi | steps/faz-9/01a-proje-yapisi.md | tamam |
| 01b-aktiviteler | steps/faz-9/01b-aktiviteler.md | bekliyor |
| 02-gantt | steps/faz-9/02-gantt.md | bekliyor |
| 03-planlanan-gerceklesen | steps/faz-9/03-planlanan-gerceklesen.md | bekliyor |
| 04-is-plani-ice-aktarma | steps/faz-9/04-is-plani-ice-aktarma.md | bekliyor |
| 05-ek-is-teminat-iadesi-kesin-hesap | steps/faz-9/05-ek-is-teminat-iadesi-kesin-hesap.md | bekliyor |

## Devir notları (son 3)

### 01a-proje-yapisi — tamam (cb66654)
- Ne var: core `structure.py` (`create/update/delete_location`, `create/update/delete_work_item`; hata `duplicate_code`, `invalid_parent`, `in_use`, `invalid_reference`), izin `core.structure.write`; uçlar `POST /projects/{id}/locations|work-items`, `PATCH/DELETE /locations/{id}`, `/work-items/{id}`; `WorkItemOut` artık quantity, weight, cost_code_id, location_id; web `app/structure/ProjectStructure.tsx` (`/structure`, `treeRows`); e2e iş kalemlerini ekrandan girer (e2e.sh psql kalktı)
- Sonraki adımın kullanacağı: `GET /api/v1/projects/{id}/work-items` (aktivite → iş kalemi bağı), `structure.InUse` deseni (RESTRICT → `in_use`)
- Çalıştır: uv run pytest -q tests/db/test_structure_api.py
- Karar: D-123
- Açık/sorun: mevcut kurulumlarda yeni izin için `uv run buildowl seed` yeniden çalıştırılmalı (tekrar çalıştırılabilir)

### 05b-eksik-is-ekranlari-kapanis — tamam (9a958ca)
- Ne var: web `modules/site` (`PunchList` süzgeçli liste, `PunchForm`: `NewPunch` (`?photo=` ile fotoğraftan, kamera ile ek fotoğraf; kayıt `offlineQueue.send`), `PunchEdit`, `PunchDetail`: fotoğraflar (aşama), geçiş düğmeleri + not + düzeltme fotoğrafı, geçmiş; `punch.ts`); `PhotoDialog`'da "Eksik iş aç"; menü `site.menu.punch`; e2e site.e2e eksik iş aç → giderildi → kapat; Faz 8 raporu, Faz 9 adım dosyaları
- Sonraki adımın kullanacağı: Faz 9/01 `WorkItem` yazma uçları (şimdi yalnız `GET /projects/{id}/work-items`); `useWorkItems`, `useLocations` (site/parts.ts)
- Çalıştır: cd apps/web && pnpm vitest run src/modules/site/punch.test.tsx ; bash scripts/e2e.sh
- Karar: yok (D-122 uygulandı)
- Açık/sorun: çevrimdışı çekilen fotoğraf eksik işe sonradan eklenir (kuyruktaki fotoğrafın kimliği yok); site.e2e küçük resim kontrolü beklemeli yapıldı (zamanlama)

### 05a-eksik-is-api — tamam (b3c821e)
- Ne var: site `PunchItem`, `PunchEvent`, `PunchPhoto` (göç 0024); `punch.py` (`create_item`, `update_item`, `transition`, `add_photos`, `list_items`, `get_item`, `TRANSITIONS`); izinler `site.punch.write`, `site.punch.close`; hata `punch_transition`, `punch_note_required`, `punch_closed`, `photo_linked`; ara rapor docs/reports/2026-12-12-faz-8-ara-2.md
- Sonraki adımın kullanacağı: `GET/POST /api/v1/site/punch` (süzgeç: project_id, status, party_id, location_id, overdue), `GET/PATCH /site/punch/{id}` (`PunchDetailOut`: item (code, overdue, can_edit, transitions), photos[{stage, photo}], events), `POST /site/punch/{id}/transition` {to, note, photo_ids}, `POST /site/punch/{id}/photos`
- Çalıştır: uv run pytest -q buildowl/modules/site/tests/test_punch.py
- Karar: D-122
- Açık/sorun: menü ve ekranlar 05b'de; eksik iş olayı yayımlanmıyor (bildirim Faz 12)

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
