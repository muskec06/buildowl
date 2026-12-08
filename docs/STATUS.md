# Durum

Her oturum aşağıdaki tabloda ilk "bekliyor" veya "yarım" adımı uygular.
Kurallar: CLAUDE.md → "Oturum düzeni". Faz bitince sonraki fazın tablosu buraya
docs/steps/<faz>/ dosya adlarından kurulur.

**Sıradaki adım:** faz-0/01-iskelet (önce PROJECT.md bölüm 13 açık kararları sorulur)
**Rapor sayacı:** 0/4 tamamlanan adım (4'te ara rapor; faz sonunda faz raporu)
**Son rapor:** yok
**Tamamlanan fazlar:** yok

## Fazlar

| Faz | Ad | Adım | Durum |
| --- | --- | --- | --- |
| 0 | Temel | 6 | aktif |
| 1 | Platform | 5 | bekliyor |
| 2 | Contract API | 3 | bekliyor |
| 3 | Web temel | 7 | bekliyor |
| 4 | Pilot kurulum | 3 | bekliyor |
| 5 | Finance | 4 | bekliyor |
| 6 | Procurement + Supplier | 5 | bekliyor |
| 7 | Cost | 4 | bekliyor |
| 8 | Site + mobil | 5 | bekliyor |
| 9 | Schedule + Contract+ | 5 | bekliyor |
| 10 | Ops+ | 3 | bekliyor |
| 11 | Assistant | 4 | bekliyor |
| 12 | Mobil paket | 3 | bekliyor |

## Faz 0 — Temel

| Adım | Dosya | Durum |
| --- | --- | --- |
| 01-iskelet | steps/faz-0/01-iskelet.md | bekliyor |
| 02-hesap-cekirdegi | steps/faz-0/02-hesap-cekirdegi.md | bekliyor |
| 03-platform-sema | steps/faz-0/03-platform-sema.md | bekliyor |
| 04-modul-kaydi | steps/faz-0/04-modul-kaydi.md | bekliyor |
| 05-contract-sema | steps/faz-0/05-contract-sema.md | bekliyor |
| 06-excel-ice-aktarma | steps/faz-0/06-excel-ice-aktarma.md | bekliyor |

## Devir notları (son 3)

### planlama — tamam (ilk commit)
- Ne var: docs/PROJECT.md (rev. 2), CLAUDE.md, DECISIONS.md, Faz 0 adım dosyaları, examples/*.xlsx
- Sonraki adımın kullanacağı: PROJECT.md bölüm 4 (modül sözleşmesi), bölüm 6 (hesap kuralları)
- Açık/sorun: PROJECT.md bölüm 13'teki 10 açık karar henüz sorulmadı; yığın (D-001) onay bekliyor

## Denenip alınmayanlar
- Frappe/ERPNext üzerine kurmak: hakediş/barter/çek mantığı yine baştan yazılır, lisans ürünleşmeyi kısıtlar (D-002)
