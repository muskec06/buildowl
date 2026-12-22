# Faz 14 / 02 — Android provası (emülatör)

**Oku:** docs/MOBIL.md, `apps/mobile/scripts/`, 01 devir notu.

**Amaç:** Mobil paket gerçek Android'de denensin; mağaza hesabı ve kalıcı anahtar istemeden.

**Yapılacaklar**
- GitHub Actions emülatöründe uygulama: giriş, CSP altında Capacitor köprüsü, sunucu kapalıyken
  "Sunucuya ulaşılamıyor" ve "Yeniden dene".
- Çalıştırma anında üretilen geçici anahtarla imzalı APK ve AAB; sürüm numarası doğrulanır.
- Çıkan hatalar düzeltilir; docs/MOBIL.md güncellenir. Faz kapanışı ve raporu.

**Bitti sayılır:** iş akışı yeşil; CI yeşil.

**Kapsam dışı:** iOS cihaz, gerçek FCM/APNs, mağaza.
