# Faz 5 / 02 — Çek

**Oku:** PROJECT.md bölüm 5 "Cheque" (grep); faz-5/01 devir notu; core belge durum altyapısı.

**Amaç:** Verilen ve alınan çeklerin vade ve durum takibi; çekle ödeme bağlantısı.

**Yapılacaklar**
- Cheque: yön (verilen / alınan), banka, çek no, keşideci, muhatap firma (Party), vade, tutar.
- Durum makinesi: portföyde → verildi | ciro edildi → ödendi; ya da iade / karşılıksız.
  Her geçiş tarihli ve denetimli; geçersiz geçiş servis katmanında reddedilir.
- Ödeme aracı çek ise Payment 1─1 Cheque (01'deki ödemeye bağlanır).
- Uyarı: vadesi geçmiş ve ödenmemiş çek (calc; tarih Europe/Istanbul günü).
- API: liste (süzgeç: yön, durum, vade aralığı, firma), ayrıntı, oluştur, durum değiştir.

**Bitti sayılır:** durum makinesi tüm geçişleriyle ve vadesi geçen uyarısıyla test edilir; push.

**Kapsam dışı:** banka mutabakatı, çek görüntüsü okuma (OCR), ekranlar (04).
