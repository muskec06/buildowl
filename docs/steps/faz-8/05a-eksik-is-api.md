# Faz 8 / 05a — Eksik iş API

**Oku:** 01a ve 04a devir notları.

**Amaç:** Eksik/kusurlu işlerin (punch list) fotoğraflı takibi için kayıt ve uçlar.

**Yapılacaklar**
- Kayıt `site_punch_item`: konum, iş kalemi, sorumlu firma, açıklama, fotoğraflar, son tarih,
  durum (açık → giderildi → kapandı; yeniden açılabilir), durum geçmişi.
- Uçlar: liste (süzgeç: durum, firma, konum, gecikmiş), oluşturma (fotoğraflarla), ayrıntı,
  düzeltme, durum geçişi (notla), fotoğraf ekleme.
- Testler: API (akış, izinler, geçersiz geçiş, bağlı fotoğraf silinmez).

**Bitti sayılır:** eksik iş açılıp giderildi → kapandı akışı API'den çalışır; push.

**Kapsam dışı:** ekranlar, e2e ve faz kapanışı (05b); anlık bildirim (Faz 12), firma portalı.
