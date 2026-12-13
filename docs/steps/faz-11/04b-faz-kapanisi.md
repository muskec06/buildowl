# Faz 11 / 04b — Faz kapanışı

**Oku:** STATUS devir notları (01a–04a), docs/history/faz-11.md; PROJECT.md bölüm 9 ve
bölüm 12 (Faz 12 satırı).

**Amaç:** Faz 11'i kapatmak ve Faz 12'yi (Mobil paket) hazırlamak.

**Yapılacaklar**
- Anahtar ortamdaysa elle: `uv run pytest -q -m live` ve `uv run buildowl assistant-eval
  --provider claude --limit 5` (ücretli; sonucu rapora yaz). Anahtar yoksa raporda "bekliyor".
- Faz 11 raporu (docs/reports/YYYY-MM-DD-faz-11-faz-sonu.md, TEMPLATE biçiminde).
- Faz 12 adım dosyaları: 01-capacitor, 02-anlik-bildirim, 03-magaza-dagitimi
  (PROJECT.md bölüm 9 ve 12'den).
- STATUS: Faz 11 tablosu ve devir notları docs/history/faz-11.md'ye; Faz 12 tablosu.
  CLAUDE.md "Mevcut faz" güncellemesi.

**Bitti sayılır:** rapor, Faz 12 adım dosyaları ve STATUS/CLAUDE.md push edildi.

**Kapsam dışı:** Faz 12 kodu; mağaza hesapları (Faz 12'de kullanıcıya sorulur).
