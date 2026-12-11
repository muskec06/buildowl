# Faz 6 / 02 — Satınalma talebi ve teklif (procurement)

**Oku:** PROJECT.md bölüm 5 "Request / Quote / PurchaseOrder / Delivery" (grep); 01 devir notu;
core belge altyapısı (onay akışı, numara); calc para kuralları.

**Amaç:** Satırlı satınalma talebi ve tedarikçi tekliflerinin karşılaştırılması.

**Yapılacaklar**
- `uv run buildowl new-module procurement`; izinler `procurement.read|write|approve`; belge türleri
  `procurement.request` (TLP) ve `procurement.quote` (TKL; onay akışı yok, kayıt).
- Request: proje, tarih, ihtiyaç tarihi, açıklama; satır: tanım, miktar, birim, gider türü
  (CostCode, zorunlu), isteğe bağlı iş kalemi. Quote: talep, firma (Party), tarih, geçerlilik,
  para birimi TRY; satır: talep satırı, birim fiyat (KDV hariç), KDV oranı; tutarlar calc'ta
  (`calc/procurement.py`: satır tutarı, KDV, toplam; Decimal, ROUND_HALF_UP).
- Karşılaştırma ucu: talep satırı × teklif matrisi, satır ve toplam en düşük işaretli.
- API: liste/ayrıntı/oluştur/düzenle (taslak), onaya gönder; denetim; `cost.read` olmayan tutar görmez.
- Testler: calc (tutar, KDV, yuvarlama), servis (satır kuralları, izin), karşılaştırma.

**Bitti sayılır:** onaylı talebe birden çok teklif girilir ve karşılaştırılır (otomatik test); push.

**Kapsam dışı:** sipariş/teslim (03), ekranlar (04), döviz.
