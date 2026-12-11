# Rapor — Faz 7: Cost (faz-sonu) — 2026-12-11

## Özet
- Dönem: faz-7/01-butce → faz-7/04b-maliyet-panosu-kapanis; tamamlanan adım: 5; yarım: 0
- Genel durum: yolunda; bütçe, sözleşmesiz gider ve proje maliyet özeti API + ekran + pano +
  Excel + uçtan uca testle hazır

## Tamamlananlar
- 01-butce (e92f1c4): gider türü kırılımında bütçe, onay, revizyon zinciri
- 02-sozlesmesiz-gider (73998fb): küçük alım/harç/fatura girişi, onay, ödemeye bağlanma
- 03-proje-maliyet-ozeti (323d0a1): bütçe / taahhüt / gerçekleşen / bitiş tahmini / sapma / ödenen
- 04a-maliyet-ekranlari (076b5ac): maliyet özeti, bütçe ve gider ekranları
- 04b-maliyet-panosu-kapanis (1e26d66): pano kutusu, Excel raporu, uçtan uca test, Faz 8 adımları

## Kalite
- Testler: pytest 269/269 (slow hariç); altın test (v2 Excel toplamları): geçti
- ruff / pyright: temiz; web: tsc + eslint temiz, vitest 109/109; e2e (contract, cost,
  dashboard, finance, procurement, shell, supplier): geçti

## Kararlar
- D-114: bütçe belgesi ve revizyon; D-115: sözleşmesiz gider ve ödemesi
- D-116: maliyet özeti girdileri (sağlayıcılar `cost.sources`, `cost.paid`) ve hesap kuralları

## Riskler ve açık konular
- Birimi girilmemiş sözleşmeler "gider türü yok" satırına düşer → aktarılan sözleşmelerde birim
- Nakit akışı sipariş/gider ödemelerini ayrı satırda göstermiyor
- Bütçe Excel'den aktarılmıyor; aylık maliyet eğrisi yok

## Kullanıcıdan beklenenler
- Pilot sunucu/alan adı, SMTP, onay limitleri, uzak yedek hedefi; bileşen vitrini onayı (D-085)
- Bütçenin hangi gider türü düzeyinde girileceği; Excel ödeme girişleri ve fatura girişi kararı

## Sonraki dönem
- faz-8/01-fotograf, 02-cevrimdisi-kuyruk, 03-gunluk-rapor, 04-ilerleme-girisi
