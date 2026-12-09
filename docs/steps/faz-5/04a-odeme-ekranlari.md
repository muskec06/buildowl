# Faz 5 / 04a — Ödeme ekranları ve nakit akışı bileşeni

**Oku:** faz-5/01–03 devir notları; apps/web/src/modules/contract (liste/form kalıbı, D-094);
apps/web/src/design bileşenleri.

**Amaç:** Ödemeler web'de: liste, form (dağıtım düzenleyici), ayrıntı + onay; panoda nakit akışı.

**Yapılacaklar**
- Manifest menüsü `/finance` (ödemeler) ve `MODULE_SCREENS.finance`.
- Ödemeler listesi (kayıtlı görünüm, dışa aktarma yoksa yalnız liste) ve formu: firma, tarih,
  tutar, yöntem, dekont, dağıtımlar (hakediş / avans seçimi, hedefin kalan borcu, dağıtılmamış
  tutar), sunucu hataları (`allocation_exceeds_payment`, `invalid_allocation_target`).
- Ödeme ayrıntısı: belge başlığı (onaya gönder / onay / iptal ortak uçlar), dağıtımlar ve
  borç aşımı uyarısı.
- Nakit akışı pano bileşeni `finance.cashflow` (Chart: ödenen + planlanan, tablo görünümü) ve
  Excel bağlantısı. i18n (tr + en); yalnız design bileşenleri.
- Testler: vitest (form dağıtım toplamı, liste, bileşen).

**Bitti sayılır:** tsc + eslint + vitest yeşil; push.

**Kapsam dışı:** çek ekranları, sözleşmede ödemeler sekmesi, e2e, faz kapanışı (04b).
