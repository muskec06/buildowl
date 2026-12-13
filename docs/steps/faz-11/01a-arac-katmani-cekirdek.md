# Faz 11 / 01a — Araç katmanı: asistan modülü, kesme ve maskeleme

**Oku:** PROJECT.md bölüm 10 (grep "## 10."); `buildowl/core/tools.py` (`describe_tools`,
`call_tool`); `buildowl/core/registry.py` (`AssistantTool`); contract manifest'teki araçlar.

**Amaç:** Asistanın araçları çağıracağı katman güvenli ve ölçülü olsun.

**Yapılacaklar**
- `assistant` modülü (`new-module`); izin `assistant.use`; kuruluş parametreleri
  `assistant.enabled` (varsayılan kapalı), `assistant.mask_parties` (varsayılan açık),
  `assistant.daily_limit_user`, `assistant.daily_limit_org`, `assistant.max_rows`.
- `run_tool`: kullanıcının yetkisiyle `call_tool`; çıktı JSON, listeler `max_rows` ile kesilir
  ve kesilen yer bildirilir; maskeleme açıkken firma adları `Firma-N` takma adıyla gider,
  argümanlardaki ve yanıttaki takma adlar gerçek ada çevrilir.
- Testler: kesme, maskeleme gidiş-dönüş, ayarlar, izin ve proje kapsamı, tutar maskesi.

**Bitti sayılır:** testler ve modül sınırı denetimi yeşil.

**Kapsam dışı:** diğer modüllerin araçları (01b), sağlayıcı ve sohbet (02), arayüz.
