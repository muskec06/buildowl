# Mobil uygulama (Capacitor)

BuildOwl telefonda iki yolla kullanılır: tarayıcıdan PWA olarak (ana ekrana ekle) veya bu
belgedeki mağaza/firma içi uygulama ile. İkisi de aynı web kodunu çalıştırır (D-020, D-139).

## Nasıl çalışır
- Uygulama firmanın kendi BuildOwl sunucusunu açar (`https://<firma sunucusu>`); web kodu
  pakete gömülmez. Sunucu güncellenince uygulama da güncellenmiş olur; mağazaya yeniden
  gönderim yalnız yerel kabuk (simge, ad, izinler) değişince gerekir.
- Oturum, fotoğraf yükleme (kamera dosya seçicide), şantiye çevrimdışı kuyruğu ve Excel dışı
  her ekran tarayıcıdakiyle aynıdır. Sunucuya ulaşılamazsa paketteki "Sunucuya ulaşılamıyor"
  sayfası açılır (Türkçe/İngilizce, cihaz diline göre); cihazda kuyruğa alınmış kayıtlar
  bağlantı gelince gönderilir.
- Sınırlar: Excel/PDF dışa aktarma uygulamada indirme yapmaz (masaüstünden); Android'de
  service worker olduğu için son açılan ekranlar çevrimdışı açılabilir, iOS'ta açılamaz.

## Ayarlar (derleme anı, ortam değişkeni)
| Değişken | Anlamı |
| --- | --- |
| `BUILDOWL_MOBILE_SERVER_URL` | Firma sunucusunun kök adresi, yalnız https (zorunlu) |
| `BUILDOWL_MOBILE_APP_ID` | Mağaza kimliği, ters alan adı (varsayılan `app.buildowl.mobile`) |
| `BUILDOWL_MOBILE_APP_NAME` | Simge altındaki ad (varsayılan `BuildOwl`) |
| `BUILDOWL_MOBILE_SSO_HOSTS` | Tek oturum açma varsa kimlik sağlayıcının alan adı, birden çoksa virgülle (örn. `login.microsoftonline.com`); boşsa giriş sayfası telefonun tarayıcısında açılır ve uygulamada oturum açılmaz |

Her firma için ayrı paket üretilir (firma kendi sunucusunu kullandığı için).

## Android paketi
Gerekenler: Node 22, pnpm, JDK 21, Android Studio (veya Android SDK komut satırı araçları).
```bash
cd apps/mobile
pnpm install
export BUILDOWL_MOBILE_SERVER_URL=https://santiye.ornekfirma.com.tr
pnpm add:android      # ilk sefer: android/ klasörünü üretir (depoya girmez)
pnpm sync             # ayar veya kabuk değişince
cd android && ./gradlew assembleDebug   # app/build/outputs/apk/debug/app-debug.apk
```
Emülatörde yerel geliştirme için `BUILDOWL_MOBILE_SERVER_URL=http://10.0.2.2:4173` (yalnız
yerel adreslerde http kabul edilir).

## iOS paketi
macOS + Xcode gerekir: `pnpm add:ios`, `pnpm sync` (sürümü de yazar), `npx cap open ios`;
Xcode'da ekip (Apple Developer hesabı) seçilir, Product → Archive → App Store Connect veya
"Enterprise/Ad Hoc" dağıtım.

## Sürüm ve imzalı paket (D-141)
- Sürüm tek kaynaktan: depodaki `pyproject.toml` sürümü (sunucu sürümüyle aynı). Mağaza yapı
  numarası `((ana×100+ara)×100+yama)×100+BUILDOWL_MOBILE_BUILD`; aynı sürümü yeniden göndermek
  için `BUILDOWL_MOBILE_BUILD=1` (0–99). `pnpm sync` veya `pnpm version` native projelere yazar.
- Android imzası yalnız ortamdan (anahtar dosyası ve parolalar depoya girmez, yedeği firmada
  güvenli yerde): `BUILDOWL_ANDROID_KEYSTORE` (dosya yolu), `BUILDOWL_ANDROID_KEYSTORE_PASSWORD`,
  `BUILDOWL_ANDROID_KEY_ALIAS`, `BUILDOWL_ANDROID_KEY_PASSWORD`, isteğe bağlı
  `BUILDOWL_ANDROID_RELEASE_TYPE` (`AAB` mağaza, varsayılan; `APK` firma içi). Komut:
  `pnpm release:android` → `android/app/build/outputs/{bundle,apk}/release/`. `ANDROID_HOME`
  Android SDK klasörünü göstermeli.
  Anahtar üretimi: `keytool -genkeypair -v -keystore release.jks -alias buildowl -keyalg RSA -keysize 4096 -validity 10000`.
- GitHub'da elle: Actions → `mobile-release` (sunucu adresi ve yapı numarası girilir); gizli
  değerler `BUILDOWL_ANDROID_KEYSTORE_BASE64` (`base64 -w0 release.jks`), parola/alias ve
  isteğe bağlı `BUILDOWL_GOOGLE_SERVICES_JSON`; yoksa derleme atlanır.
- Simge ve açılış görseli: `apps/web/public/icon.svg`'den 1024×1024 PNG üretip
  `npx @capacitor/assets generate --assetPath <klasör>` (native projeler üretildikten sonra).

## Firma içi dağıtım
- Android: imzalı APK (`BUILDOWL_ANDROID_RELEASE_TYPE=APK`) MDM (Intune, Workspace ONE vb.) ile
  ya da doğrudan dağıtılır; telefonda "bilinmeyen kaynak" izni gerekir. Güncellemede aynı
  anahtarla imzalanmalı.
- iOS: Apple Business Manager (özel uygulama), TestFlight veya Enterprise programı; hepsi
  Apple Developer hesabı ister.

## Mağaza
- Metinler (TR/EN, mağaza sınırları test edilir): `apps/mobile/store/listing.json`; gizlilik
  bildirimi: `apps/mobile/store/privacy.md` (mağazaya web adresi olarak verilir, firmanın sitesinde
  yayımlanır). Hesap uygulamada açılmadığı için hesap silme yöneticidedir (bildirimde yazar).
- Veri güvenliği formu (Google) / gizlilik etiketleri (Apple): toplanan veri = kullanıcının
  girdiği iş kayıtları ve fotoğraflar, firmanın sunucusunda; reklam ve izleme yok; push
  belirteci; asistan açıksa yapay zekâ sağlayıcısı.

## Yayın kontrol listesi
1. Sunucu sürümü yayında ve https çalışıyor; `BUILDOWL_PUSH_PROVIDER` gerçek sağlayıcıda.
2. `pyproject.toml` sürümü doğru; aynı sürüm yeniden gönderiliyorsa `BUILDOWL_MOBILE_BUILD` arttı.
3. `BUILDOWL_MOBILE_SERVER_URL`, `BUILDOWL_MOBILE_APP_ID` (bir kez seçilir, sonra değişmez),
   `BUILDOWL_MOBILE_APP_NAME` doğru; `google-services.json` (Android push) yerinde.
4. Simge/açılış görselleri üretildi; `pnpm sync` hatasız.
5. Test cihazında: giriş, fotoğraf yükleme, çevrimdışı kayıt → bağlantı gelince gönderim,
   onay ekranı, bildirim izni ve bildirime dokununca ekran, çıkışta bildirim kaydı silindi.
6. Sunucu kapalıyken "Sunucuya ulaşılamıyor" sayfası ve "Yeniden dene".
7. İmzalı paket üretildi; anahtar ve parolalar güvenli yerde, yedekli.
8. Mağaza metinleri, ekran görüntüleri (TR/EN), gizlilik bildirimi adresi, iletişim e-postası.
9. Sürüm notu (`docs/releases/<sürüm>.md`, "Mobil uygulama" bölümü).

## Telefon bildirimi (D-140)
- Sunucuda push açıksa (KURULUM "İzleme ve uyarılar") uygulama girişten sonra izin ister,
  cihazı kaydeder; çıkışta kayıt silinir. Bildirime dokununca ilgili ekran açılır (onaylar,
  sistem durumu). Metin kısa, tutar/not yok.
- Android: Firebase projesinin `google-services.json` dosyası `android/app/` içine konur
  (depoya girmez); dosya yoksa push'u sunucuda açmayın. iOS: Xcode'da "Push Notifications"
  yeteneği ve APNs anahtarı. Gerçek gönderici (FCM/APNs) hesaplar açılınca `PushSender` arayüzüne eklenir.

## Bilinen konu
- Capacitor sunucu adresinden yükleme modunu "üretim için önerilmez" diye işaretler; App Store
  incelemesi uygulamayı "web sitesi sarmalayıcı" sayabilir. Firma içi dağıtımda (MDM, Apple
  Business, APK) sorun yoktur. 03'te bu mod korundu (D-141): reddedilirse önce Apple Business
  Manager özel uygulaması; o da olmazsa web kodunu pakete gömme ayrı adım olarak yazılır.

## Güvenlik politikası (CSP) ve WebView sürümü
Sunucu, sayfayla birlikte Content-Security-Policy gönderir (`deploy/Caddyfile`). Android 14
emülatöründe (WebView 113) Capacitor köprüsü bu politikayla çalışır. Çok eski WebView sürümlerinde
köprü satır içi betik ekler ve politika engeller; çözüm cihazda "Android System WebView"
güncellemesidir, politika gevşetilmez.

## Cihaz denemesi (hesap ve sunucu gerekmez)
`mobile-devices` iş akışı: emülatörde sunucusuz açılış, giriş, fotoğraf, yeniden başlatma,
çevrimdışı açılış, tek oturum açma; geçici anahtarla imzalı APK ve AAB. `ios` iş akışı (elle): iOS paketi simülatörde.
Kamera, gerçek bildirim ve gerçek telefon yayın kontrol listesinde elle denenir.
