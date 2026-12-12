# Rapor — Faz 9: Schedule + Contract+ (faz-sonu) — 2026-12-12

## Özet
- Dönem: faz-9/01a-proje-yapisi → faz-9/05b-kapanis-ekranlari-faz-sonu; tamamlanan adım: 9; yarım: 0
- Genel durum: yolunda; iş programı (Gantt, kritik yol, S eğrisi, MS Project aktarımı) ve
  sözleşme kapanışı (ek iş, teminat iadesi, kesin hesap) kullanılabilir
- Ara rapor sayacı: 05a ile 4/4 doldu; bu faz sonu raporu o dönemi de kapsar (04b–05b)

## Tamamlananlar
- 01a proje yapısı (cb66654): konum ve iş kalemi yönetimi
- 01b aktiviteler (579b237): takvim, bağlar (FS/SS/FF + gecikme), kritik yol, temel plan
- 02a/02b Gantt (7ffc689, d5ebe0c): sürükle-bırak ve klavyeyle taşınan Gantt ekranı
- 03 planlanan-gerçekleşen (0cd6e0f): S eğrisi, şantiye ilerlemesinden gerçekleşen, gecikme uyarısı
- 04a/04b iş planı içe aktarma (009ab12, f9749f0): MS Project XML önizleme + tekrar aktarılabilir uygulama
- 05a kapanış API (52040a9): ek iş emri (EKI), teminat iadesi (TIA, ödenebilir), kesin hesap (KHS)
- 05b kapanış ekranları (4924edb): sözleşme sayfasında "Kapanış", belge sayfaları, onay kutusu bağlantıları

## Kalite
- Testler: pytest 308/308 (slow hariç); altın test (v2 Excel toplamları): geçti
- ruff / pyright: temiz; web: tsc + eslint temiz, vitest 160/160; e2e (11 dosya, 134 kontrol): geçti

## Kararlar
- D-123 konum/iş kalemi core'da; D-124 iş programı ve kritik yol; D-125 S eğrisi ve eşik
- D-126 MS Project XML aktarımı; D-127 sözleşme kapanış belgeleri

## Riskler ve açık konular
- .mpp ikili dosya okunmaz; MS Project'ten XML kaydı gerekir
- Kesin hesap onayda değil gönderimde hesaplanır; onay beklerken gelen ödeme rakama girmez
- Kesin hesaptan sonra hakediş iptali için önce kesin hesap iptal edilmeli (bilinçli kısıt, D-127)

## Kullanıcıdan beklenenler
- Pilot sunucu/alan adı, SMTP, onay limitleri, uzak yedek hedefi; bileşen vitrini onayı (D-085)
- Faz 10/01 için kimlik sağlayıcı seçimi (Entra / Google / Keycloak; dış hizmet kaydı)

## Sonraki dönem
- Faz 10 Ops+: 01-sso-oidc, 02-izleme-ve-uyari, 03-firma-sunucusuna-tasima-kilavuzu
