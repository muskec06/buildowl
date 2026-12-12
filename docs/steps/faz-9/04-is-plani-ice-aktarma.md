# Faz 9 / 04 — İş planı içe aktarma (MS Project XML)

**Oku:** 01 devir notu; Faz 0 06-excel-ice-aktarma deseni (`buildowl import-xlsx`).

**Amaç:** MS Project XML dosyasından iş kalemi + aktivite + bağımlılık aktarmak.

**Yapılacaklar**
- Ayrıştırıcı (defusedxml): Task (WBS → iş kalemi kodu, ad, başlangıç/bitiş, süre, özet görev →
  üst kalem), PredecessorLink (tip + gecikme), Baseline. Bilinmeyen alanlar yok sayılır.
- Önizleme + uygulama: `POST /schedule/import?dry_run=true` (eklenecek/güncellenecek/hatalı
  satırlar), aynı dosya tekrar aktarılınca kod üzerinden güncellenir; CLI `buildowl import-mpp-xml`.
- Web: dosya seçme, önizleme tablosu, uygula.
- Testler: kurgusal küçük XML örneği (repoya `tests/fixtures/`), tekrar aktarma, döngü reddi.

**Bitti sayılır:** örnek XML aktarılır, Gantt'ta görünür; push.

**Kapsam dışı:** .mpp ikili biçimi, Primavera.
