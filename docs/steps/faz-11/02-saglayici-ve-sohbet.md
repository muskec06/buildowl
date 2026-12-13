# Faz 11 / 02 — Sağlayıcı ve sohbet

**Oku:** 01 devir notu; PROJECT.md bölüm 10; `claude-api` becerisi (güncel model kimliği,
araç kullanımı döngüsü).

**Amaç:** Kullanıcı soru sorar; asistan araçları çağırır, yanıtı araç çıktılarına bağlı verir.

**Yapılacaklar**
- `LLMProvider` arayüzü (mesajlar + araç tanımları → metin / araç çağrıları, kullanım sayacı);
  `FakeProvider` (testler ve e2e; betiklenmiş yanıtlar, ağ yok); Claude sağlayıcısı (varsayılan
  Haiku sınıfı model; anahtar yalnız `BUILDOWL_ANTHROPIC_API_KEY` ortam değişkeninde).
- Sohbet servisi: araç döngüsü (en fazla N tur), günlük sınırlar, soru ve araç adları denetim
  kaydına; yanıttaki her rakamın bir araç çıktısında geçtiği denetlenir (geçmiyorsa uyarı).
- API: `POST /api/v1/assistant/chat` (akışsız ilk sürüm), `GET /assistant/usage`.
- Web: sağ panelde sohbet (yalnız `assistant.enabled` ve `assistant.use`); yanıtta ekran
  bağlantıları; i18n; vitest + e2e (sahte sağlayıcı).
- KURULUM: anahtar, sınırlar, gizlilik seçenekleri.

**Kullanıcıya sorulur:** Claude API hesabı ve aylık harcama sınırı (PROJECT.md bölüm 13/10).
Yanıt gelmezse adım sahte sağlayıcıyla biter, gerçek sağlayıcı anahtar gelince açılır.

**Bitti sayılır:** sahte sağlayıcıyla testler ve e2e yeşil.

**Kapsam dışı:** rapor metni üretimi (03), değerlendirme seti (04), yazma işlemleri.
