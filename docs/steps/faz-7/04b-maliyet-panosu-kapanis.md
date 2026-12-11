# Faz 7 / 04b — Maliyet panosu, Excel ve faz kapanışı

**Oku:** 04a devir notu; finance `to_xlsx` (Excel kalıbı); `procurement/widgets.tsx`.

**Amaç:** Pano bileşeni, Excel dışa aktarma, uçtan uca test ve Faz 7'nin kapanışı.

**Yapılacaklar**
- Pano bileşeni `cost.summary` (bütçe, bitiş tahmini, sapma; `Stat`; roller: editor, approver,
  admin).
- `GET /api/v1/cost/summary.xlsx?project_id=&lang=` (özet satırları + kaynaklar); özet ekranında
  "Excel indir".
- e2e `cost.e2e.mjs` (bütçe → onay → gider → onay → özet rakamları).
- Faz 7 raporu; Faz 8 adım dosyaları (PROJECT.md bölüm 12); STATUS/CLAUDE.md faz güncellemesi.

**Bitti sayılır:** e2e yeşil; rapor ve Faz 8 adım dosyaları push edildi.

**Kapsam dışı:** grafikli trend (aylık maliyet eğrisi), asistan.
