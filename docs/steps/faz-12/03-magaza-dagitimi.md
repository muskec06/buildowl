# Faz 12 / 03 — Mağaza dağıtımı

**Oku:** 01–02 devir notları; docs/MOBIL.md; docs/KURULUM.md.

**Amaç:** Uygulama Google Play ve App Store'a (veya firma içi dağıtıma) çıkarılabilsin;
sürüm ve imzalama tekrarlanabilir olsun.

**Yapılacaklar**
- Sürüm numarası tek kaynaktan (web + paket); değişiklik notu şablonu (TR/EN).
- İmzalama: anahtarlar yalnız CI gizlisi / yerel dosya (repoya girmez); Android App Bundle ve
  iOS arşiv komutları; isteğe bağlı CI işi (anahtarlar yoksa atlanır).
- Mağaza metinleri ve görseller (i18n), gizlilik bildirimi (hangi veri, nereye; asistan ve
  push sağlayıcısı dahil), hesap silme yolu.
- Firma içi dağıtım seçeneği (Android APK / MDM) belgede.
- docs/MOBIL.md: yayın kontrol listesi.

**Bitti sayılır:** imzasız/test imzalı paketler üretilebiliyor; kontrol listesi ve metinler
hazır; Faz 12 raporu.

**Kapsam dışı:** mağaza hesaplarının açılması ve ücretleri (Google Play, Apple Developer) —
kullanıcıya sorulur (dış hizmet kararı); yayın, hesaplar gelince kullanıcıyla yapılır.
