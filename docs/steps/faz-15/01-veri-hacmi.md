# Faz 15 / 01 — Büyük veriyle hız denemesi

**Oku:** docs/PROJECT.md bölüm 2, 01-kurulum-provasi ve 02-android-provasi devir notları.

**Amaç:** Yıllarca kullanılmış, çok projeli bir kurulumda ekranlar yavaşlıyor mu, veri eksik
görünüyor mu; pilottan önce, sunucu istemeden ölçülsün.

**Yapılacaklar**
- `scripts/volume.py`: ayrı veritabanında kurgusal, büyük kuruluş (servislerle kurulan kayıtlar
  SQL ile çoğaltılır); bütün GET uçlarının süresi, sorgu sayısı ve yanıt boyutu.
- Yavaş uçlar ve kayıt sayısıyla artan sorgular düzeltilir; rakamlar değişmez.
- Ölçüm GitHub Actions'ta sınırla çalışır (haftalık değil: elle ve ilgili yollar değişince).

**Bitti sayılır:** her uç sınırın altında; testler ve CI yeşil.

**Kapsam dışı:** eşzamanlı kullanıcı yükü, tarayıcı çizim hızı, ekran tasarımı.
