# Faz 16 / 03 — Tarayıcı hızı

**Oku:** faz-15 devir notu (`scripts/volume.py`), apps/web/src/design/components/DataTable.tsx, Gantt.tsx.

**Amaç:** Büyük veride ekranlar masaüstünde ve yavaş bir telefonda donmadan açılıyor mu.

**Yapılacaklar**
- `scripts/screens.sh`: bütün ekranlar gerçek tarayıcıda; süre, en uzun donma, sayfa boyutu, hata, taşma.
- Çıkan yavaşlıklar tasarım bileşenlerinde giderilir; CI'da denetlenir.

**Bitti sayılır:** hiçbir ekranda hata veya taşma yok; yavaş telefonda en uzun donma 1 sn'nin altında; CI yeşil.

**Kapsam dışı:** gerçek telefonda ölçüm, sunucu tarafında sıralama ve süzme.
