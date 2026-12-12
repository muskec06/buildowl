# Faz 9 / 01a — Proje yapısı: konum ve iş kalemi yönetimi

**Oku:** Faz 8 son devir notları (04a/04b ilerleme); PROJECT.md bölüm 5 (`WorkItem`, `Location`); D-121.

**Amaç:** Projenin konumlarını ve iş kalemlerini (kod, birim, plan miktarı, ağırlık) yönetmek.

**Yapılacaklar**
- core: konum ve iş kalemi yazma uçları (ekle/düzelt/sil; ağaç, proje içinde tekil kod, döngü
  reddi; kullanılan kayıt silinmez); izin `core.structure.write`.
- Web: "Proje yapısı" ekranı (`/structure`; ağaç tabloları, ekle/düzelt/sil penceresi).
- e2e: ilerleme senaryosunun iş kalemleri ekrandan girilir (veritabanına doğrudan yazma kalkar).
- Testler: API + vitest.

**Bitti sayılır:** iş kalemleri ekrandan yönetilir; push.

**Kapsam dışı:** aktiviteler (01b), içe aktarma (04).
