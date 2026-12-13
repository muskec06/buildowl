# Faz 11 / 04 — Değerlendirme seti ve faz kapanışı

**Oku:** 01–03 devir notları; PROJECT.md bölüm 10 ("Değerlendirme"), bölüm 12 (Faz 12 satırı).

**Amaç:** Asistanın doğru aracı seçip doğru rakamı verdiği ölçülsün; Faz 11'i kapatmak.

**Yapılacaklar**
- `evals/assistant/`: soru → beklenen araç çağrıları ve rakam listesi (kurgusal "Örnek …" verisi;
  gerçek firma verisi girmez), en az 30 soru (Türkçe ağırlıklı).
- `buildowl assistant-eval [--provider fake|claude]`: puan (araç isabeti, rakam isabeti),
  özet tablo; sahte sağlayıcıyla CI'da, gerçek sağlayıcıyla elle (ücretli, kullanıcı onayıyla).
- Faz 11 raporu; Faz 12 adım dosyaları; STATUS/CLAUDE.md faz güncellemesi.

**Bitti sayılır:** değerlendirme komutu sahte sağlayıcıyla yeşil; rapor ve Faz 12 adımları push edildi.

**Kapsam dışı:** model ince ayarı, çoklu sağlayıcı karşılaştırması.
