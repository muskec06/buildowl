# Faz 7 / 04 — Maliyet ekranları ve panosu

**Oku:** 01–03 devir notları; `apps/web/src/modules/procurement` (ekran örneği); D-106, D-107.

**Amaç:** Bütçe, gider ve maliyet özetinin web'de kullanılması; faz kapanışı.

**Yapılacaklar**
- Menü "Maliyet" `/cost`: bütçe (gider türü tablosu, revizyon, onay), giderler (liste, form,
  belge başlığı), maliyet özeti (ağaç tablo; bütçe/taahhüt/gerçekleşen/bitiş tahmini/sapma,
  sapma eksi ise uyarı rengi; Excel indir — sunucuda `GET /cost/summary.xlsx`, finance `to_xlsx`
  kalıbı; 03'ten taşındı).
- Pano bileşeni `cost.summary` (bütçe, bitiş tahmini, sapma; `@/design` `Stat`).
- i18n tr + en; vitest; e2e `cost.e2e.mjs` (bütçe → onay → gider → özet).
- Faz 7 raporu; Faz 8 adım dosyaları (PROJECT.md bölüm 12); STATUS/CLAUDE.md faz güncellemesi.
  Büyürse 04a (ekranlar) / 04b (pano + e2e + kapanış) diye bölünür.

**Bitti sayılır:** ekranlar + e2e yeşil; rapor ve Faz 8 adım dosyaları push edildi.

**Kapsam dışı:** grafikli trend (aylık maliyet eğrisi), asistan.
