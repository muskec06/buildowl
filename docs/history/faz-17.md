# Faz 17 — devir notu arşivi

| Adım | Durum |
| --- | --- |
| 01-ciddi-kusurlar | tamam |
| 02-orta-duzey | tamam |
| 03-cila | tamam |

### 03-cila — tamam (8d8a238)
- Ne var: design `Logo`, `PageTitle`/`usePageTitle` (sekme adı); iki parçalı giriş ekranı; `useForm` ilk hatalı alana gider; bildirimden belgeye bağlantı
- Sonraki adımın kullanacağı: her ekran başlığı `PageTitle` ile yazılır; sayılar `StatGrid` içinde
- Çalıştır: bash scripts/screens.sh
- Karar: D-152
- Açık/sorun: logo ürünün baykuşu; firma logosu kullanıcıdan gelir. Gerçek telefonda bakılmadı

### 02-orta-duzey — tamam (8d8a238)
- Ne var: `DataTable` tek tıkla açılır, md altında kart çizer (`meta.card`, `meta.nowrap`); `MenuItem.group` ve `icon`; `DocumentOut.amount_hidden`; `NotFound`
- Sonraki adımın kullanacağı: yeni menü kaydı grup ve kendine ait simge ister (tests/test_document_describe.py)
- Çalıştır: cd apps/web && pnpm test
- Karar: D-151
- Açık/sorun: telefonda form içi kalem tabloları yana kayar

### 01-ciddi-kusurlar — tamam (8d8a238)
- Ne var: `DocumentType.describe` (modüllerde describe.py) → onay kutusu özeti; `history_event`, `display_names`; web `DocumentPage` + `ContextPanel` (olay, kişi, yorum yazma); giriş hatası 401 sıfırlamasından ayrıldı
- Sonraki adımın kullanacağı: yeni belge türü `describe` verir; belge ekranı `DocumentPage` ile sarılır
- Çalıştır: uv run pytest -q buildowl/modules/contract/tests/test_api.py tests/test_document_describe.py
- Karar: D-150
- Açık/sorun: ara onay adımları geçmişte değil, başlıktaki adım listesinde notuyla görünür

