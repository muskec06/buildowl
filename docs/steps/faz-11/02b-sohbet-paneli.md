# Faz 11 / 02b — Sohbet paneli

**Oku:** 02a devir notu; `apps/web/src/design` bileşenleri.

**Amaç:** Kullanıcı uygulamanın içinden asistana sorar; yanıtta ilgili ekranlara bağlantı görür.

**Yapılacaklar**
- Web: sağ panelde sohbet (yalnız `assistant.use` ve `GET /assistant/usage` → `enabled` ve
  `available`); seçili proje `project_id` olarak gider; son birkaç soru-yanıt `history`.
- Yanıtta araç → ekran bağlantıları (`tools[].web_path`), `unverified` rakamlar için uyarı,
  günlük kullanım (`usage`), hata kodları (`assistant_off`, `assistant_limit_user|org`,
  `assistant_provider`) için i18n metinleri.
- vitest + e2e (`BUILDOWL_ASSISTANT_PROVIDER=fake`).
- Dağıtım: compose ve `.env.example` (`BUILDOWL_ANTHROPIC_API_KEY`, `BUILDOWL_ANTHROPIC_MODEL`);
  KURULUM: anahtar, model, sınırlar (`assistant.*` parametreleri), gizlilik seçenekleri.

**Bitti sayılır:** web testleri ve e2e sahte sağlayıcıyla yeşil.

**Kapsam dışı:** rapor metni (03), değerlendirme seti (04), akışlı yanıt.
