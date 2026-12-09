# Rapor — Faz 2: Contract API (faz-sonu) — 2026-12-09

## Özet
- Dönem: faz-2/01-sozlesme → faz-2/03-ozet; tamamlanan adım: 3; yarım: 0
- Genel durum: yolunda; sözleşme ve hakediş işlerinin tamamı API'den yapılabiliyor, sıradaki iş web arayüzü.

## Tamamlananlar
- 01-sozlesme (58a8203): sözleşme listele/oluştur/düzenle/onaya gönder/düzelt; ortak belge uçları (onay, ret, iptal, yorum, geçmiş, bekleyen onaylarım); tekrar gönderime dayanıklı yazma.
- 02-hakedis (bd41612): hakediş önizleme (kaydetmeden hesap + uyarı), taslak düzenleme ile yeniden hesap, düzeltme; hakedişli sözleşme iptal edilemez.
- 03-ozet (c6b162e): proje/birim/taraf özeti, aylık akış, uyarı listesi; aynı fonksiyonlar asistan aracı olarak kayıtlı.

## Kalite
- Testler: 123/123; altın test (v2 Excel toplamları): geçti — artık özet API'sinden de birebir
- ruff / pyright (strict core+calc) / modül sınırı: temiz; web: henüz yok

## Kararlar
- D-075..D-078: modül yönlendiricisi, ortak belge uçları, sözleşme düzeltme numarası, hata kodları, Idempotency-Key, imleç
- D-079..D-081: hakediş uyarıları, modül vetosu (Conflict), hakediş düzeltmesi
- D-082..D-083: asistan aracı kaydı, özet tabanı (onaylı / onayda dahil / tümü)

## Riskler ve açık konular
- GitHub Actions işleri faturalandırma nedeniyle başlamıyor → hesap ayarı kullanıcıda; testler yerelde.
- Ödemeler Faz 5'e kadar yok: kalan borç = toplam ödenecek, avans mahsubu uyarısı (ödenen avans 0) görünebilir.
- Faz 3/01'de bileşen vitrini kullanıcı onayına sunulacak; onay gelmeden ekranlara geçilmez (PROJECT.md bölüm 8).

## Kullanıcıdan beklenenler
- Faz 3/01 sonunda bileşen vitrini onayı (renk, yoğunluk, genel görünüm).
- Pilot onay limitleri ve rol listesi (Faz 4 öncesi); SMTP hizmeti kararı (Faz 4).

## Sonraki dönem
- faz-3/01-tasarim-sistemi (vitrin + onay), 02-kabuk, 03-liste-form-altyapisi, 04-sozlesmeler
