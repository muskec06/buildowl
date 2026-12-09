# Faz 3 / 02 — Kabuk

**Oku:** PROJECT.md bölüm 8 (Kabuk), bölüm 9 (PWA); 01 devir notu; D-075, D-072.

**Amaç:** Giriş, menü, proje seçici, komut paleti, bildirimler; PWA olarak kurulabilir.

**Yapılacaklar**
- OpenAPI'den TypeScript istemci üretimi (`pnpm gen:api`, betik); TanStack Query sarmalayıcı;
  hata kodu → i18n mesaj eşlemesi (`detail.code`).
- Giriş/çıkış/TOTP ekranı, oturum süresi dolunca girişe dönüş.
- Sol menü manifestten (çekirdek uç: kullanıcının görebileceği menü + modüller); proje seçici;
  komut paleti (Ctrl+K: menü + son belgeler); bildirim zili (okunmamış sayısı, liste, okundu).
- Sağ bağlam paneli kalıbı (geçmiş, yorum, ek) — belge kimliğiyle çalışır.
- PWA: manifest, service worker (yalnız kabuk önbelleği), kurulabilirlik.

**Bitti sayılır:** giriş → menü → bildirim akışı Playwright ile test; tsc + vitest temiz; push.

**Kapsam dışı:** Liste/form altyapısı (03), çevrimdışı kuyruk (Faz 8), modül ekranları.
