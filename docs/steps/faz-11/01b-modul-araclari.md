# Faz 11 / 01b — Modül araçları

**Oku:** 01a devir notu; `buildowl/modules/assistant/service.py` (`run_tool`); her modülün
`service.py` özet fonksiyonları ve manifest'i; contract `summary.py` (araç deseni).

**Amaç:** Asistan finans, maliyet, satın alma, şantiye ve iş programı sorularını da yanıtlayabilsin.

**Yapılacaklar**
- Manifest `assistant_tools`: finance (açık borçlar / nakit akışı özeti), cost (bütçe–gerçekleşen),
  procurement (açık siparişler), site (günlük rapor özeti), schedule (gecikmeler). Her araç
  mevcut servis fonksiyonunu çağırır; yeni hesap yazılmaz; tutarlar `Decimal` string.
- Kayıtlar ekran bağlantısı taşır (`web_path`); açıklama anahtarları i18n (TR + EN).
- Testler: her araç için izin, proje kapsamı, tutar maskesi; `run_tool` ile maskeleme.

**Bitti sayılır:** araç testleri ve modül sınırı denetimi yeşil.

**Kapsam dışı:** sağlayıcı ve sohbet (02), arayüz.
