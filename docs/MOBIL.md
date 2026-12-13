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
macOS + Xcode gerekir: `pnpm add:ios`, `pnpm sync`, `npx cap open ios`; imzalama ve yayın
Faz 12/03'te.

## Telefon bildirimi (D-140)
- Sunucuda push açıksa (KURULUM "İzleme ve uyarılar") uygulama girişten sonra izin ister,
  cihazı kaydeder; çıkışta kayıt silinir. Bildirime dokununca ilgili ekran açılır (onaylar,
  sistem durumu). Metin kısa, tutar/not yok.
- Android: Firebase projesinin `google-services.json` dosyası `android/app/` içine konur
  (depoya girmez); dosya yoksa push'u sunucuda açmayın. iOS: Xcode'da "Push Notifications"
  yeteneği ve APNs anahtarı. Hesaplar ve gerçek gönderici Faz 12/03 sonrası.

## Bilinen konu
- Capacitor sunucu adresinden yükleme modunu "üretim için önerilmez" diye işaretler; App Store
  incelemesi uygulamayı "web sitesi sarmalayıcı" sayabilir. Firma içi dağıtımda (MDM, Apple
  Business, APK) sorun yoktur; mağaza gerekirse 03'te web kodunu pakete gömme seçeneği
  değerlendirilir (D-139).
