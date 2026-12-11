# Faz 7 / 03 — Proje maliyet özeti

**Oku:** 01–02 devir notları; PROJECT.md bölüm 6 formülü; D-103 (sağlayıcılar);
procurement `order_total`, `procurement.delivery.recorded`; contract özet servisi.

**Amaç:** Gider türü kırılımında bütçe / taahhüt / gerçekleşen / ödenen / bitiş tahmini / sapma.

**Yapılacaklar**
- calc `cost.py`: `CostLine` (bütçe, taahhüt, gerçekleşen, ödenen), `project_cost`
  (`kalan_taahhüt`, `bitiş_tahmini`, `sapma`; bölüm 6), üst gider türüne toplama. KDV hariç.
- Girdiler sağlayıcı `cost.commitments` ile (gider türü başına, KDV hariç):
  - contract: güncel sözleşme bedeli (taahhüt), onaylı brüt hakediş (gerçekleşen);
  - procurement: onaylı sipariş (taahhüt), teslim alınan miktar × birim fiyat (gerçekleşen);
  - cost: onaylı sözleşmesiz gider (gerçekleşen = taahhüt).
  Ödenen: finance `contract_payments` + sipariş/gider dağıtımları (KDV dahil, ayrı sütun).
- Uç `GET /api/v1/cost/summary?project_id=` (+ `.xlsx`); tutarlar `cost.read` yoksa maskeli.
- Altın test korunur; çapraz modül testleri `tests/integration/test_cost_summary.py`.

**Bitti sayılır:** sözleşme + hakediş + sipariş + teslim + gider ile özet rakamları elle hesaplanan
beklenenle eşit; push.

**Kapsam dışı:** ekranlar (04), tahmin düzeltme girişi, nakit akışına sipariş/gider satırı.
