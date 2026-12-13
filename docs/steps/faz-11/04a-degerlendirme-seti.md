# Faz 11 / 04a — Değerlendirme seti

**Oku:** 01–03 devir notları; PROJECT.md bölüm 10 ("Değerlendirme"), bölüm 12 (Faz 12 satırı).

**Amaç:** Asistanın doğru aracı seçip doğru rakamı verdiği ölçülsün.

**Yapılacaklar**
- `evals/assistant/`: soru → beklenen araç çağrıları ve rakam listesi (kurgusal "Örnek …" verisi;
  gerçek firma verisi girmez), en az 30 soru (Türkçe ağırlıklı).
- `buildowl assistant-eval [--provider fake|claude]`: puan (araç isabeti, rakam isabeti),
  özet tablo; sahte sağlayıcıyla CI'da, gerçek sağlayıcıyla elle (ücretli, kullanıcı onayıyla).

**Bitti sayılır:** değerlendirme komutu sahte sağlayıcıyla yeşil (CI'da da).

**Kapsam dışı:** model ince ayarı, çoklu sağlayıcı karşılaştırması; faz kapanışı (04b).
