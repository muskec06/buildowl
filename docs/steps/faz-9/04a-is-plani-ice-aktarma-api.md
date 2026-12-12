# Faz 9 / 04a — İş planı içe aktarma: ayrıştırıcı, uç, CLI

**Oku:** 01b devir notu; Faz 0 06-excel-ice-aktarma deseni (`buildowl import-xlsx`).

**Amaç:** MS Project XML dosyasından iş kalemi + aktivite + bağımlılık aktarmak (arka uç).

**Yapılacaklar**
- Ayrıştırıcı (defusedxml): Task (WBS → iş kalemi kodu, ad, başlangıç/bitiş, süre, özet görev →
  üst kalem), PredecessorLink (tip + gecikme), Baseline. Bilinmeyen alanlar yok sayılır.
- Önizleme + uygulama: `POST /schedule/import?dry_run=true` (eklenecek/güncellenecek/hatalı
  satırlar), aynı dosya tekrar aktarılınca kod üzerinden güncellenir; CLI `buildowl import-mpp-xml`.
- Testler: kurgusal küçük XML örneği (repoya `tests/fixtures/`), tekrar aktarma, döngü reddi.

**Bitti sayılır:** örnek XML API/CLI ile aktarılır; push.

**Kapsam dışı:** web ekranı (04b), .mpp ikili biçimi, Primavera.
