# Faz 18 — devir notu arşivi

| Adım | Durum |
| --- | --- |
| 01-telefonda-kalemler | tamam |
| 02-sunucuda-siralama | tamam |

### 02-sunucuda-siralama — tamam (506d09b)
- Ne var: `core/listing.py` (`ListView`, `ListColumn`, `list_page`), `core/api/common.py` (`page_start`, `list_out`); yedi uzun liste ve hakediş/sözleşme Excel'i; web `useServerView`, `DataTable remote`
- Sonraki adımın kullanacağı: yeni uzun liste: süzgeç modeli `ListView`'dan türer, servis sütunları adlandırıp `list_page` çağırır
- Çalıştır: uv run pytest -q tests/integration/test_list_views.py
- Karar: D-153
- Açık/sorun: günlük rapor, eksik iş, firma ve bütçe listeleri hâlâ tarayıcıda sıralanır (kısa)

### 01-telefonda-kalemler — tamam (506d09b)
- Ne var: design `Table` md altında satırı blok yapar (`.bo-stack`, etiketler başlıktan); `screens.sh` yana kayan tabloyu yakalar
- Sonraki adımın kullanacağı: yeni tablolar kendiliğinden uyar; küçük ızgara için `stack={false}`
- Çalıştır: bash scripts/screens.sh
- Karar: D-154
- Açık/sorun: gerçek telefonda bakılmadı

