# Faz 20 / 03 — Erişilebilirlik denetimi ve saklanan sırlar

**Amaç:** Erişilebilirlik hataları CI'da yakalansın; iki adımlı doğrulama sırrı veritabanında açık durmasın (D-052).

**Yapılacaklar**
- axe denetimi ekran taramasına eklenir; bulunan hatalar düzeltilir.
- TOTP sırrı `BUILDOWL_SECRET_KEY`'den türetilen anahtarla şifrelenir; mevcut kayıtlar göçle çevrilir.
- Virüs taraması: isteğe bağlı ClamAV bağlantısı (varsayılan kapalı).

**Bitti sayılır:** axe ciddi hata vermez; eski kullanıcılar girişe devam eder; testler yeşil.

**Kapsam dışı:** dış güvenlik testi.
