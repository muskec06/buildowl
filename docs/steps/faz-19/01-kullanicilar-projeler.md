# Faz 19 / 01 — Kullanıcılar, roller, projeler

**Amaç:** Kullanıcı ve proje yönetimi bugün yalnız komut satırı veya SQL ile yapılıyor; pilotta yönetici ekrandan yapabilmeli.

**Yapılacaklar**
- `core/accounts.py`: kullanıcı listesi, ekleme, düzenleme (ad, e-posta, kuruluş ve proje rolleri), kapatma/açma, kilit açma, parola yenileme, iki adımlı doğrulamayı sıfırlama (`core.users.manage`).
- Yönetici kendi yetkisini kaldıramaz, kendini kapatamaz; en az bir etkin yönetici kalır (eşzamanlı istekte de).
- `core/projects.py`: proje ekleme, adını/kodunu değiştirme, kapatma/açma (yeni izin `core.projects.manage`).
- `/api/v1/admin/users|roles|projects`; web `/admin/users`, `/admin/projects`; menü ve komut paleti.

**Bitti sayılır:** yetkisiz 403, başka kuruluş 404, denetim kaydında gizli bilgi yok; e2e: yönetici kullanıcı ekler, yeni kullanıcı giriş yapar; testler yeşil.

**Kapsam dışı:** rol tanımı (izin kümesi) düzenleme, davet e-postası (02), oranlar ve onay kuralları (03).
