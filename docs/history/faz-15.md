# Faz 15 — devir notu arşivi

| Adım | Durum |
| --- | --- |
| 01-veri-hacmi | tamam |

### 01-veri-hacmi — tamam (737b011)
- Ne var: scripts/volume.py (kurgusal büyük kuruluş, bütün GET uçlarının süre/sorgu/boyut ölçümü); CI `volume` işi; core/approvals.py `pending_for_user` sabit sayıda sorgu; `/site/reports` ve `/site/punch` sayfalı (`cursor`, `next_cursor`); liste Excel'i ayrı iş parçacığında
- Sonraki adımın kullanacağı: yeni GET ucu kendiliğinden ölçülür; yeni yol parametresi `ID_SQL`'e eklenir
- Çalıştır: uv run python scripts/volume.py (yaklaşık 1 dk; `--reuse` hazır veriyle)
- Karar: D-146
- Açık/sorun: eşzamanlı kullanıcı yükü ve tarayıcı çizim hızı ölçülmedi; 13 bin satırlık Excel yaklaşık 3 sn sürer

