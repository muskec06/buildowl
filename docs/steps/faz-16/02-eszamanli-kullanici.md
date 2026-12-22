# Faz 16 / 02 — Aynı anda çok kullanıcı

**Oku:** faz-15 devir notu (`scripts/volume.py`), docs/KURULUM.md.

**Amaç:** Büyük veride 50–100 kişi aynı anda çalışırken hata çıkıyor mu, ekranlar yavaşlıyor mu.

**Yapılacaklar**
- `scripts/load.py`: gerçek API süreci ve HTTP; sanal kullanıcılar ekran açar, kayıt girer, Excel alır.
- Çıkan darboğaz ve hatalar giderilir; CI'da hatasız çalışması denetlenir.

**Bitti sayılır:** 50 kullanıcıda hata yok; CI yeşil.

**Kapsam dışı:** gerçek sunucu ölçümü, tarayıcı çizim hızı.
