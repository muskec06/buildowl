# Faz 5 / 01 — Ödeme ve dağıtım

**Oku:** PROJECT.md bölüm 5 "Payment", bölüm 6 (kalan avans / kalan borç, uyarılar) (grep);
docs/MODULE_GUIDE.md; calc/contract.py (`Payment`, `PaymentKind`); contract/summary.py (ödemeler boş).

**Amaç:** Ödeme kaydı ve hakedişe / avansa dağıtımı; sözleşme özetinde ödenen ve kalan borç gerçek olur.

**Yapılacaklar**
- `uv run buildowl new-module finance`; manifest: izinler `finance.payment.read|write|approve`,
  belge türü `finance.payment` (numara, durum, onay akışı, olaylar `finance.payment.approved|cancelled`).
- Payment: tarih, firma (Party), tutar (KDV dahil), araç (nakit / havale / çek), dekont no,
  açıklama; Allocation: hedef türü (`claim` | `advance` | `purchase_order` — sonuncusu Faz 6'da
  açılır), hedef kimliği, tutar. Σ dağıtım ≤ ödeme tutarı; dağıtım > kalan borç uyarısı (calc).
- Modül sınırı: finance hakediş ödenecek tutarını contract servis arayüzünden okur; contract
  ödemeleri finance'tan çekirdek servis kaydıyla alır (manifestte `provides`/`requires` gibi
  bir sözleşme; modül yoksa boş liste). Karar DECISIONS'a.
- API: liste (süzgeç: proje, firma, tarih, durum), ayrıntı, oluştur/düzenle (taslak), onaya
  gönder, iptal; denetim kaydı; `cost.read` olmayan tutar görmez.
- Testler: dağıtım kuralları (calc), onaylı ödeme sonrası sözleşme özeti (kalan avans, kalan
  borç), modül kapalıyken contract davranışı aynı, altın testler yeşil.

**Bitti sayılır:** onaylı ödeme hakedişe dağıtılınca sözleşme özeti ve pano uyarıları değişir
(otomatik test); push.

**Kapsam dışı:** çek (02), nakit akışı (03), ekranlar (04), banka entegrasyonu, muhasebe kaydı.
