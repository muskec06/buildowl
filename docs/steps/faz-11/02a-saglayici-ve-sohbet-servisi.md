# Faz 11 / 02a — Sağlayıcı ve sohbet servisi

(02-saglayici-ve-sohbet bölündü: 02a sunucu, 02b web paneli.)

**Oku:** 01b devir notu; PROJECT.md bölüm 10; `claude-api` becerisi (araç kullanımı döngüsü).

**Amaç:** Kullanıcı soru sorar; asistan araçları çağırır, yanıtı araç çıktılarına bağlı verir.

**Yapılacaklar**
- `LLMProvider` arayüzü (mesajlar + araç tanımları → metin / araç çağrıları, kullanım sayacı);
  `FakeProvider` (betiklenmiş yanıtlar, ağ yok); Claude sağlayıcısı (resmî SDK; anahtar yalnız
  `BUILDOWL_ANTHROPIC_API_KEY`, model `BUILDOWL_ANTHROPIC_MODEL` ortam değişkeninde).
- Sohbet servisi: araç döngüsü (en fazla N tur), günlük sınırlar, soru ve araç adları denetim
  kaydına; yanıttaki her rakamın bir araç çıktısında geçtiği denetlenir (geçmiyorsa uyarı).
- API: `POST /api/v1/assistant/chat` (akışsız ilk sürüm), `GET /api/v1/assistant/usage`.

**Kullanıcıya sorulur:** Claude API hesabı ve aylık harcama sınırı. Yanıt gelmezse adım sahte
sağlayıcıyla biter, gerçek sağlayıcı anahtar gelince açılır.

**Bitti sayılır:** sahte sağlayıcıyla servis ve API testleri yeşil; Claude sağlayıcısı sahte
HTTP taşımasıyla test edilir.

**Kapsam dışı:** web paneli ve e2e (02b), rapor metni (03), değerlendirme seti (04), yazma.
