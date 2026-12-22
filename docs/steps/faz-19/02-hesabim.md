# Faz 19 / 02 — Hesabım ve parolamı unuttum

**Amaç:** Parola değiştirme, iki adımlı doğrulama ve oturum kapatmanın API'si var, ekranı yok; parolasını unutan kullanıcı yöneticiye bağımlı.

**Yapılacaklar**
- `/account`: ad, dil, parola, iki adımlı doğrulama (kurulum kodu, doğrulama, kapatma), bütün oturumları kapatma, bildirim tercihlerine bağlantı.
- Yöneticinin verdiği parola ilk girişte değiştirilir (`must_change_password`).
- Parolamı unuttum: tek kullanımlık, süreli bağlantı e-postayla; hesabın varlığı belli edilmez; istek sınırı. SMTP kapalıysa düğme görünmez.

**Bitti sayılır:** sahte SMTP ile uçtan uca test; bağlantı ikinci kez ve süresi geçince çalışmaz; testler yeşil.

**Kapsam dışı:** kurtarma kodları, WebAuthn.
