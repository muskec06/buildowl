# Rapor — Faz 1: Platform (faz-sonu) — 2026-12-09

## Özet
- Dönem: faz-1/01-kimlik-rol → faz-1/05-bildirim; tamamlanan adım: 5; yarım: 0
- Genel durum: yolunda; ortak platform (kimlik, belge, dosya, onay, bildirim) hazır, Faz 2 başlayabilir.

## Tamamlananlar
- 01-kimlik-rol (339d3e9): e-posta + parola girişi, isteğe bağlı TOTP, rol/proje izni, tutar gizleme.
- 02-belge-altyapisi (a4bd7e1): belge durumu, otomatik numara, geçmiş, yorum, etiket, düzeltme.
- 03-dosya-deposu (70b4adf): ekler, fotoğraf küçük resmi/tarih/konum, yerel disk veya S3.
- 04-onay-akisi (0b31ebf): tür + tutar limiti + rol ile sıralı onay, görev ayrılığı, gerekçeli ret.
- 05-bildirim (69043b7): onaya gönderilen belge onaylayıcıya bildirim düşer; onay/ret hazırlayana; tercih ve okundu.

## Kalite
- Testler: 112/112; altın test (v2 Excel toplamları): geçti
- ruff / pyright (strict core+calc) / modül sınırı: temiz; web: henüz yok

## Kararlar
- D-047..D-052 kimlik; D-053..D-059 belge; D-060..D-064 dosya; D-065..D-070 onay; D-071..D-074 bildirim
- D-023 ve D-059 değişti/kapandı → docs/history/decisions-archive.md

## Riskler ve açık konular
- GitHub Actions işleri faturalandırma nedeniyle başlamıyor → hesap ayarı kullanıcıda; testler yerelde.
- E-posta bildirimi için SMTP hizmeti seçilmedi → dış hizmet kararı, pilot öncesi (Faz 4) sorulacak.
- Onay hataları ve modül uçları için HTTP eşlemesi yok → Faz 2/01'de.
- HEIC fotoğraf, virüs taraması → Faz 8 / pilot öncesi.

## Kullanıcıdan beklenenler
- Pilot firmanın onay limitleri ve rol listesi (Faz 4 öncesi).
- GitHub Actions faturalandırma ayarı.

## Sonraki dönem
- faz-2/01-sozlesme: modül yönlendirici, ortak API altyapısı (imleç, Idempotency-Key, hata kodları)
- faz-2/02-hakedis, faz-2/03-ozet (Faz 2 sonu: Faz 3 adım dosyaları)
