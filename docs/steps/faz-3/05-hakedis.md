# Faz 3 / 05 — Hakediş ekranları

**Oku:** 04 devir notu; faz-2/02 devir notu; D-079, D-081.

**Amaç:** Hakediş girişi önizlemeli form; onay kutusu (bekleyen onaylarım).

**Yapılacaklar**
- Hakediş formu: brüt, barter, diğer, elle kesintiler; her değişiklikte `/preview` ile canlı
  hesap ve uyarılar; kaydet/gönder.
- Hakediş listesi (sözleşme ve proje düzeyinde, dönem süzgeci).
- "Onayımı bekleyenler" ekranı (`/api/v1/approvals/pending`), onay/ret (gerekçe) iletişim kutusu.
- Ekler: fatura/foto yükleme (`/api/v1/files`) bağlam panelinde.

**Bitti sayılır:** Playwright: hakediş gir → önizleme tutarları calc ile aynı → gönder → onayla;
tsc + vitest temiz; push.

**Kapsam dışı:** Ödeme (Faz 5), pano (06).
