# Faz 5 / 04 — Finance ekranları

**Oku:** faz-5/01–03 devir notları; apps/web/src/modules/contract (liste/form kalıbı, D-094);
apps/web/src/design bileşenleri.

**Amaç:** Ödeme, dağıtım, çek ve nakit akışı web'de; Excel'deki ödeme takibinin yerini alır.

**Yapılacaklar**
- Ödemeler listesi (kayıtlı görünüm, dışa aktarma) ve formu: dağıtım düzenleyici (hakediş /
  avans seçimi, kalan borç gösterimi, canlı sunucu doğrulaması), onay akışı.
- Çekler listesi (vade süzgeci, durum rozetleri) ve durum değiştirme eylemleri.
- Sözleşme ayrıntısında ödemeler sekmesi (finance servisinden; modül kapalıysa gizli).
- Nakit akışı pano bileşeni ve ayrıntı sayfası; i18n (tr + en); yalnız design bileşenleri.
- Uçtan uca: ödeme oluştur → dağıt → onayla → sözleşme özeti değişir; çek vadesi uyarısı.

**Bitti sayılır:** tsc + eslint + vitest + e2e yeşil; push. Faz 5 sonu: faz raporu ve Faz 6 adım
dosyaları (PROJECT.md bölüm 12).

**Kapsam dışı:** mobil özel ekranlar, toplu ödeme içe aktarma (gerekirse ayrı adım).
