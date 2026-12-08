# Faz 1 / 04 — Onay akışı

**Oku:** PROJECT.md bölüm 4 (Belge altyapısı → Onay akışı), bölüm 7 (onay limitleri).

**Amaç:** Belge türü + tutar limiti + rol ile tanımlanan, görev ayrılığı denetimli onay akışı.

**Yapılacaklar**
- `core/approvals`: kural tablosu (org, belge türü, tutar aralığı, gereken rol, sıra); kurallar
  veriden okunur, kodda modül adı geçmez.
- Onaya gönder → sıralı onay adımları → son onayda belge `onaylı`; ret → `taslak` + gerekçe.
- Görev ayrılığı: hazırlayan ≠ onaylayan (ödeyen kuralı finance'te bu altyapıyı kullanır).
- Tutar `calc`'tan gelir (Decimal); limit karşılaştırması Decimal ile.
- Bekleyen onaylar sorgusu (kullanıcı başına), denetim kaydı.
- Testler: limit eşikleri (sınır değerler), görev ayrılığı reddi, çok adımlı onay, ret akışı.

**Bitti sayılır:** örnek belge türüyle tüm senaryolar test edilir; push.

**Kapsam dışı:** Bildirim gönderimi (05), onay ekranları (Faz 3), vekâlet/izin devri.
