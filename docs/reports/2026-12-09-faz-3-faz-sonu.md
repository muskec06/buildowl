# Rapor — Faz 3: Web temel (faz-sonu) — 2026-12-09

## Özet
- Dönem: faz-3/01-tasarim-sistemi → 07b-liste-disa-aktarma; tamamlanan adım: 11 (03, 04, 05, 07 ikiye bölündü); yarım: 0
- Genel durum: yolunda; Excel listesinin yerini alacak web uygulaması uçtan uca hazır, pilot kuruluma geçiliyor

## Tamamlananlar
- 01-tasarim-sistemi, 02-kabuk: tasarım belirteçleri ve bileşen vitrini; menü, proje seçici, komut paleti, bildirimler
- 03a/03b: süzgeçli, sıralanabilir listeler ve kayıtlı görünümler; form ve belge başlığı (onay/iade/iptal/düzeltme)
- 04a/04b, 05a/05b: sözleşme ve hakediş ekranları (canlı sunucu hesabı), proje hakediş listesi, "Onayımı bekleyenler", ekler
- 06-ozet-panosu (5d2edbd): ana sayfa proje panosu — toplamlar, aylık akış ve birim grafikleri (tablo görünümlü), uyarılar; rol bazlı varsayılan düzen
- 07a-takip-listesi-raporu (32af580): "Sözleşme ve Hakediş Takip Listesi" düzeninde Excel; yeniden içe aktarınca doğrulama OK
- 07b-liste-disa-aktarma (d38f85d): her liste ekrandaki görünümüyle (sütun, sıralama, arama) Excel'e

## Kalite
- Testler: arka uç 142/142 (+ v2 gidiş-dönüş, yavaş), web 67/67, uçtan uca (Playwright) 31/31; altın test (v2 Excel toplamları): geçti
- ruff / pyright: temiz; web (tsc + eslint + vitest): temiz
- E2E'de hakediş "onaya gönder" adımında bir zamanlama hatası bulundu ve düzeltildi (yanıt beklenir)

## Kararlar
- D-085..D-096: tasarım sistemi, kabuk, liste/form altyapısı, sözleşme ve hakediş ekranları, onay kutusu
- D-097: pano bileşenleri manifestten, grafik kuralları (tek eksen, doğrulanmış palet, metin Decimal'den)
- D-098: takip listesi dışa aktarımı içe aktarıcının biçimini birebir kullanır
- D-099: liste dışa aktarımı ekrandaki görünümü sunucuda uygular; başlıklar sunucu kataloğundan

## Riskler ve açık konular
- Firma (taraf) yönetim ekranı yok; firmalar Excel aktarımıyla geliyor → Faz 4 kurulumunda yönetici aracı veya ek adım
- Uçtan uca testler CI'da değil; GitHub Actions faturalandırması açık → Faz 4/01
- Takip listesinde "ŞUAN HAKEDİŞ (RAPOR AYI)" ve "KONTROL" sütunları yok (calc karşılığı yok, D-098)

## Kullanıcıdan beklenenler
- Bileşen vitrini ve ekranlar için görsel onay (/vitrin, ana sayfa panosu, /contract)
- Faz 4 için: sunucu sağlayıcısı ve alan adı, SMTP hizmeti, pilot onay limitleri ve rolleri

## Sonraki dönem
- faz-4/01-kurulum-paketi, 02-yedek-geri-yukleme, 03-yukseltme
