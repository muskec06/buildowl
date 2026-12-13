# Faz 12 / 01 — Capacitor paketi

**Oku:** PROJECT.md bölüm 9 (Mobil); D-020; `apps/web/src/main.tsx` (service worker),
`apps/web/src/modules/site/parts.ts` (çevrimdışı kuyruk); docs/KURULUM.md.

**Amaç:** Aynı web kodu Android ve iOS uygulaması olarak paketlenebilsin; tarayıcı/PWA
sürümü değişmeden çalışmaya devam etsin.

**Yapılacaklar**
- `apps/mobile` (veya `apps/web` içinde `capacitor.config.ts`): Capacitor çekirdeği, Android
  ve iOS projeleri; web derlemesi (`pnpm build`) paketin içine kopyalanır. Sürüm ve lisans
  seçimi DECISIONS'a.
- API adresi: paket içinde göreli `/api` çalışmaz → derleme/çalışma anı ayarı (sunucu adresi
  ilk açılışta girilir veya derlemede verilir); çerez yerine güvenli depoda oturum gerekirse
  çekirdekte tek yerde (karar DECISIONS'a). CORS/izinli köken listesi sunucu ayarına.
- Yerel yetenekler arayüz arkasında: kamera (fotoğraf yükleme ekranı), ağ durumu
  (çevrimdışı kuyruk tetikleyicisi); tarayıcıda mevcut web API'leri kullanılmaya devam eder.
- Service worker paket içinde devre dışı (Capacitor kendi dosyalarını sunar); kuyruk
  `Idempotency-Key` ile aynı kalır.
- Testler: vitest ile platform arayüzü (web/native seçimi); Android derlemesi araç zinciri
  varsa CI'da `assembleDebug`, yoksa adım belgede komutla biter.

**Bitti sayılır:** web testleri ve e2e yeşil; Android hata ayıklama paketi yerelde üretilebilir
(komutlar docs/MOBIL.md'de); PWA davranışı değişmedi.

**Kapsam dışı:** anlık bildirim (02), mağaza hesapları ve imzalama (03), iOS derlemesi
(macOS gerekir; komutlar belgelenir).
