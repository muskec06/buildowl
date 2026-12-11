# Faz 7 / 02 — Sözleşmesiz gider

**Oku:** 01 devir notu; finance `PaymentTarget`/`ALLOCATABLE` (D-112 sipariş hedefi örneği).

**Amaç:** Sözleşmeye veya siparişe bağlı olmayan giderlerin (küçük alım, harç, fatura) kaydı.

**Yapılacaklar**
- Belge türü `cost.expense` (GDR); tablo `cost_expense`: proje, tarih, gider türü, firma (isteğe
  bağlı), açıklama, tutar (KDV hariç), KDV oranı, belge no. İzinler `cost.expense.write`,
  `cost.expense.approve`. Göç.
- calc: gider KDV dahil tutar (`procurement.line_amount` benzeri, ortak fonksiyon `calc`'ta).
- Servis + uçlar `/api/v1/cost/expenses[/{id}[/submit]]`, liste filtresi (proje, tarih, gider türü).
- Sağlayıcılar `finance.payment_targets` / `finance.open_targets`: onaylı gider ödenebilir hedef
  (`PaymentKind.EXPENSE`); ödemesi olan gider iptal edilemez (veto, D-112 kalıbı).
- Testler: API + `tests/integration/` (gider → ödeme dağıtımı, iptal vetosu).

**Bitti sayılır:** gider gir → onay → ödeme dağıtımı uçtan uca servis testinde; push.

**Kapsam dışı:** e-fatura, muhasebe kaydı, ekranlar (04).
