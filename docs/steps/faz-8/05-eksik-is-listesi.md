# Faz 8 / 05 — Eksik iş listesi ve faz kapanışı

**Oku:** 01–04 devir notları; PROJECT.md bölüm 12 (Faz 9 satırı).

**Amaç:** Eksik/kusurlu işlerin (punch list) fotoğraflı takibi; Faz 8'in kapanışı.

**Yapılacaklar**
- Kayıt `site_punch_item`: konum, iş kalemi, sorumlu firma, açıklama, fotoğraflar, son tarih,
  durum (açık → giderildi → kapandı; yeniden açılabilir), durum geçmişi.
- Uçlar + web: liste (süzgeç: durum, firma, konum), mobil hızlı giriş (fotoğraftan), ayrıntı.
- e2e `site.e2e.mjs`: fotoğraf → günlük rapor + ilerleme → onay → eksik iş aç/kapat (mobil görünüm).
- Faz 8 raporu; Faz 9 adım dosyaları; STATUS/CLAUDE.md faz güncellemesi.
  Büyürse 05a (eksik iş) / 05b (e2e + kapanış) diye bölünür.

**Bitti sayılır:** e2e yeşil; rapor ve Faz 9 adım dosyaları push edildi.

**Kapsam dışı:** anlık bildirim (Faz 12), firma portalı.
