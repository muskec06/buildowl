# Faz 16 / 01 — Bütün uçlarda erişim taraması

**Oku:** docs/PROJECT.md yetki bölümü, faz-15 devir notu.

**Amaç:** Bir kuruluşun, projenin veya tutar yetkisi olmayan kullanıcının erişmemesi gereken
veriye hiçbir API ucundan ulaşamadığı, tek tek modül testlerine güvenmeden kanıtlansın.

**Yapılacaklar**
- İki kuruluşta aynı kayıtlar API ile kurulur; bütün uçlar OpenAPI'den okunur.
- Yabancı kayıt adresi: reddedilir, kayıt değişmez. Yabancı kimlik gövdede: reddedilir.
- Yabancı kimlik süzgeçte: yanıtta sızıntı yok. Başka projenin üyesi ve tutar göremeyen rol için de.
- Yeni uç eklenince tarama kapsamı eksikse test kırmızı olur. Çıkan hatalar düzeltilir.

**Bitti sayılır:** tarama yeşil; CI yeşil.

**Kapsam dışı:** gerçek sızma testi, sunucu ve ağ ayarları.
