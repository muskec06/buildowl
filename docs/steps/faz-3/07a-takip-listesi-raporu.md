# Faz 3 / 07a — Takip listesi raporu (Excel)

**Oku:** PROJECT.md bölüm 4 (Liste: Excel dışa aktarma); faz-0/06 devir notu (sütunlar).

**Amaç:** Proje verisi "Sözleşme ve Hakediş Takip Listesi" düzeninde Excel'e; eski listeyle aynı
sayfa adları, sütun sırası, toplam satırı.

**Yapılacaklar**
- Sunucu tarafı xlsx üretimi (openpyxl): ÖZET, SÖZLEŞMELER, HAKEDİŞ, PARAMETRELER;
  rakamlar formül değil değer, calc'tan; toplam satırları `total_summaries`.
- Tutar izni yoksa tutar sütunları çıkarılır.
- Uç `GET /api/v1/contract/report.xlsx?project_id&basis&today`; panoda indirme düğmesi.

**Bitti sayılır:** dışa aktarılan dosya yeniden içe aktarılınca doğrulama OK (gidiş-dönüş testi);
push.

**Kapsam dışı:** liste görünümünden dışa aktarma (07b), PDF yazdırma şablonu, içe aktarma değişiklikleri.
