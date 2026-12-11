# Faz 7 / 01 — Bütçe

**Oku:** Faz 6 son devir notları; PROJECT.md bölüm 6 ("Proje maliyeti"), bölüm 7 (hassas alanlar);
`buildowl/modules/procurement` (modül iskeleti örneği); D-103.

**Amaç:** Proje bütçesinin gider türü (CostCode) kırılımında girilmesi ve onaylanması.

**Yapılacaklar**
- `uv run buildowl new-module cost`; manifest: belge türü `cost.budget` (BTÇ), izinler `cost.read`,
  `cost.budget.write`, `cost.budget.approve` (roller: editor/approver/admin; şantiye tutar görmez).
- Tablolar: `cost_budget` (belge, proje, açıklama), `cost_budget_line` (gider türü, tutar KDV hariç,
  not); bir gider türü bütçede bir kez. Göç.
- calc `cost.py`: `budget_total`, gider türü ağacında üst düzeye toplama (`rollup`).
- Revizyon: onaylı bütçe değişmez; revizyon = yeni bütçe belgesi; güncel bütçe = son onaylı
  (öncekinin iptali gerekmez, `revision_of` bağı). Kural DECISIONS'a.
- Servis + uçlar `/api/v1/cost/budgets[/{id}[/submit]]`, `GET /cost/budget?project_id=` (güncel).
- Testler: calc + API (oluştur, gönder, onay, revizyon, yetki, denetim kaydı).

**Bitti sayılır:** bütçe gir → onay → revizyon API testlerinde; push.

**Kapsam dışı:** ekranlar (04), maliyet özeti (03), Excel'den bütçe aktarma.
