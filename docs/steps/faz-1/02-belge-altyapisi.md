# Faz 1 / 02 — Belge altyapısı

**Oku:** PROJECT.md bölüm 4 (Belge altyapısı); D-002.

**Amaç:** Her modülün belgesi (hakediş, sipariş, ödeme ...) aynı durum, numara, geçmiş ve yorum
altyapısını kullanır; bir kez yazılır.

**Yapılacaklar**
- `core/documents`: belge türü kaydı (manifestten), durum makinesi taslak → onayda → onaylı → iptal;
  onaylı belgede değişiklik reddi; düzeltme = iptal + yeni belge (bağlantılı).
- Numara serisi: tür + yıl başına artan (`HKD-2026-0001`), eşzamanlı çağrıda çakışmasız (satır kilidi).
- Değişiklik geçmişi (alan bazlı fark), yorum, etiket, belge bağlantıları (kaynak → hedef).
- Olaylar: `<tür>.submitted`, `<tür>.approved`, `<tür>.cancelled` olay yoluna yayınlanır.
- Testler: geçersiz durum geçişi, onaylı belge düzenleme reddi, numara eşzamanlılığı, geçmiş kaydı.

**Bitti sayılır:** örnek belge türüyle tüm geçişler test edilir; push.

**Kapsam dışı:** Onay kuralları (04), ek dosyalar (03), PDF yazdırma şablonu (Faz 3), liste ekranları.
