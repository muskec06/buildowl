# Faz 9 / 04b — İş planı içe aktarma ekranı

**Oku:** 04a devir notu.

**Amaç:** MS Project XML dosyasını ekrandan önizleyip aktarmak.

**Yapılacaklar**
- Web `modules/schedule`: `/schedule/import` (dosya seçme, `POST /schedule/import` önizleme
  tablosu: tür, kod, ad, işlem, hata; sayılar; döngü uyarısı; "Uygula" → `dry_run=false`,
  sonra `/schedule`), iş programı ekranında "İçe aktar" düğmesi.
- Testler: vitest; e2e (örnek XML → önizleme → uygula → Gantt'ta görünür).

**Bitti sayılır:** örnek XML ekrandan aktarılır, Gantt'ta görünür; push.

**Kapsam dışı:** .mpp ikili biçimi, Primavera.
