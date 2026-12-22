# Faz 16 — devir notu arşivi

| Adım | Durum |
| --- | --- |
| 01-erisim-taramasi | tamam |
| 02-eszamanli-kullanici | tamam |
| 03-tarayici-hizi | tamam |

### 03-tarayici-hizi — tamam (bf5c9a3)
- Ne var: scripts/screens.sh + apps/web/e2e/volume.screens.mjs (bütün ekranlar, masaüstü ve 4 kat yavaş telefon); `DataTable` ilk 100 satırı çizer, kalanını kaydırdıkça; `Gantt` 100 satırdan uzunsa yalnız görünen kısmı çizer
- Sonraki adımın kullanacağı: yeni ekran `screens()` listesine eklenir
- Çalıştır: uv run python scripts/volume.py && bash scripts/screens.sh
- Karar: D-149
- Açık/sorun: uzun listede sıralama ve süzme bütün sayfaları indirir (yavaş telefonda ~4 sn); gerçek telefonda ölçülmedi

### 02-eszamanli-kullanici — tamam (e0c68a7)
- Ne var: scripts/load.py (sanal kullanıcılar, gerçek süreç); `BUILDOWL_API_WORKERS` (compose varsayılanı 2); çok süreçte ortak oturum anahtarı (cli.py `_api`); CI `volume` işinde 50 kullanıcı
- Sonraki adımın kullanacağı: süreçler arasında bellek paylaşılmaz; ortak durum veritabanında tutulur
- Çalıştır: uv run python scripts/volume.py && uv run python scripts/load.py --users 50 --workers 2
- Karar: D-148
- Açık/sorun: gerçek sunucuda ölçülmedi

### 01-erisim-taramasi — tamam (e0c68a7)
- Ne var: tests/integration/test_access_sweep.py: OpenAPI'deki bütün uçlar; başka kuruluş (adres, gövde, süzgeç), başka proje üyesi, tutar yetkisi olmayan rol; veri parmak izi `state`, kontrol istekleri
- Sonraki adımın kullanacağı: yeni uç veya kimlik alanı eklenince `STEPS` / `PATH_IDS` / `REFERENCES` tamamlanır, yoksa `test_sweep_is_complete` kırmızı
- Çalıştır: uv run pytest -q tests/integration/test_access_sweep.py
- Karar: D-147
- Açık/sorun: sızıntı bulunmadı; asistan ve bildirim uçları bu taramada değil (kendi testleri var)

