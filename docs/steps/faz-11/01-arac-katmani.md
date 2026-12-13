# Faz 11 / 01 — Araç katmanı

**Oku:** PROJECT.md bölüm 10 (grep "## 10."); `buildowl/core/tools.py` (`describe_tools`,
`call_tool`); `buildowl/core/registry.py` (`AssistantTool`); contract manifest'teki araçlar.

**Amaç:** Asistanın çağıracağı salt okunur araçlar her modülde hazır, güvenli ve ölçülü olsun.

**Yapılacaklar**
- `assistant` modülü iskeleti (`uv run buildowl new-module assistant`); izin `assistant.use`;
  kuruluş parametreleri: `assistant.enabled` (varsayılan kapalı), `assistant.mask_parties`,
  `assistant.daily_limit_user`, `assistant.daily_limit_org` (soru sayısı).
- Eksik modül araçları (manifest `assistant_tools`): finance (açık borç / nakit akışı özeti),
  cost (bütçe–gerçekleşen), procurement (açık siparişler), site (günlük rapor özeti),
  schedule (gecikmeler). Her araç mevcut servis fonksiyonunu çağırır; yeni hesap yazılmaz.
- Araç çıktısı özet: satır sınırı (ör. 50) + "kesildi" işareti; her tutar `Decimal` string,
  her kayıt `web_path` ile ekran bağlantısı taşır.
- Maskeleme: `assistant.mask_parties` açıkken firma adları `Firma-1…` takma adlarıyla değişir
  (eşleme yanıt dönüşünde geri açılır; sağlayıcıya gerçek ad gitmez).
- Testler: her araç için izin/kapsam (proje dışı veri dönmez), tutar maskesi, kesme, takma ad.

**Bitti sayılır:** araç testleri ve modül sınırı denetimi yeşil.

**Kapsam dışı:** model sağlayıcısı ve sohbet (02), arayüz.
