# Faz 2 / 02 — Hakediş API

**Oku:** PROJECT.md bölüm 6 (hakediş satırı); D-042, D-066; 01-sozlesme devir notu.

**Amaç:** Hakedişler HTTP üzerinden girilir, hesaplanır, onaya gönderilir.

**Yapılacaklar**
- `/api/v1/contract/claims`: liste (sözleşme/proje/dönem süzgeci, imleçli), ayrıntı, oluştur,
  taslağı güncelle (yeniden hesap `calc`), onaya gönder (`submit_claim`, onay tutarı brüt),
  onayla/reddet, iptal + düzeltme.
- Önizleme ucu: girdi → `calculate_claim` sonucu (kaydetmeden; form için).
- Elle girilen kesintiler (override) ve uyarı kodları yanıtta.
- Aynı sözleşmede hakediş sırası ve dönem çakışması kuralları (uyarı, engel değil).

**Bitti sayılır:** HTTP testleri: hesap altın değerlerle tutarlı, taslak dışı düzenleme reddi,
onay/ret, maskeleme, idempotent tekrar; push.

**Kapsam dışı:** Ödeme ve çek (Faz 5), ekranlar (Faz 3), Excel dışa aktarma (Faz 3/07).
