# Rapor — Faz 4: Pilot kurulum (faz-sonu) — 2026-12-09

## Özet
- Dönem: faz-4/01-kurulum-paketi → 03-yukseltme; tamamlanan adım: 3; yarım: 0
- Genel durum: yolunda; kurulum, yedek ve yükseltme paketi hazır, gerçek sunucuya kurulum
  kullanıcının dış hizmet kararlarını bekliyor; geliştirme Faz 5 (Finance) ile sürüyor

## Tamamlananlar
- 01-kurulum-paketi (26ad673): tek komutla kurulum (Docker Compose: veritabanı, API, web + HTTPS),
  ilk yönetici, onay kuralları dosyadan; CI'da uçtan uca test ve imaj derleme işleri
- 02-yedek-geri-yukleme (6608645, e200dc7): günlük doğrulanmış yedek (veritabanı + dosyalar),
  boş veritabanına geri yükleme; parmak izi karşılaştırması; pg istemcisi sunucu sürümüne sabit
- 03-yukseltme (f209f53): `deploy/upgrade.sh <sürüm>`; hata olursa otomatik yedekten dönüş;
  sürüm sağlık ucunda; sürüm notu ve pilot duyuru şablonu

## Kalite
- Testler: arka uç 167/167 (+ v2 gidiş-dönüş, yavaş); altın test (v2 Excel toplamları): geçti
- ruff / pyright: temiz; web (tsc + eslint + vitest): temiz (67), uçtan uca 31/31
- Yerel Docker denemesi: kurulum, giriş, pano, indirmeler; yükseltme 1.0.0→1.1.0 ve bilinçli
  bozuk 1.2.0'dan geri dönüş (göç geri alındı, veri aynı)

## Kararlar
- D-100: kurulum paketi (iki hedefli imaj, Compose, Caddy, kurulum betiği)
- D-101: yedek biçimi ve doğrulaması; pg istemcisi = sunucu ana sürümü
- D-102: yükseltme betiği, geri göç yok, yedekten dönüş

## Riskler ve açık konular
- İmajdaki PostgreSQL istemcisi kurulumu (PGDG) bu ortamda derlenemedi → CI `image` işi doğrular
- Yedekler aynı sunucuda → uzak yedek hedefi seçilmeli (dış hizmet)
- Firma (taraf) yönetim ekranı yok; firmalar Excel aktarımıyla geliyor

## Kullanıcıdan beklenenler
- Sunucu sağlayıcısı ve alan adı; SMTP hizmeti; uzak yedek hedefi
- Pilot onay limitleri ve rolleri (deploy/approval-rules.example.toml'a göre)
- Bileşen vitrini ve ekranlar için görsel onay (D-085)

## Sonraki dönem
- faz-5/01-odeme-dagitim, 02-cek, 03-nakit-akisi, 04-ekranlar
