# Faz 3 / 05b — Hakediş listesi, onay kutusu, ekler

**Oku:** 05a devir notu; core/api/documents.py (`/approvals/pending`); core/api/files.py.

**Amaç:** Proje düzeyi hakediş listesi, "Onayımı bekleyenler" ekranı, belge eki yükleme.

**Yapılacaklar**
- Hakediş listesi (proje düzeyinde, dönem ve durum süzgeci, kayıtlı görünüm).
- "Onayımı bekleyenler" ekranı (`/api/v1/approvals/pending`), satırdan onay/ret (gerekçe) iletişim kutusu.
- Ekler: fatura/foto yükleme (`/api/v1/files`) bağlam panelinde.

**Bitti sayılır:** listeler ve onay kutusu çalışır, ek yüklenir ve indirilir; birim testleri;
tsc + vitest temiz; push.

**Kapsam dışı:** Ödeme (Faz 5), pano (06).
