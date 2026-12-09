# Rapor — Faz 0: Temel (faz-sonu) — 2026-12-09

## Özet
- Dönem: 01-iskelet → 06-excel-ice-aktarma; tamamlanan adım: 6/6; yarım: 0
- Genel durum: yolunda; Excel'deki sözleşme ve hakediş verisi artık veritabanına aktarılıyor
  ve Excel'in kendi sonuçlarıyla kuruşu kuruşuna doğrulanıyor

## Tamamlananlar
- 01-iskelet (3b2e139): iskelet, kurulum betiği, CI tanımı, açık kararlar
- 02-hesap-cekirdegi (c91e2a1): hakediş/sözleşme hesapları; v2 altın toplamları tutuyor
- 03-platform-sema (65d6f25): çekirdek tablolar, değiştirilemez denetim kaydı, tohum veri
- 04-modul-kaydi (295b98f): manifest, kuruluş bazında modül aç/kapa, olay yolu, new-module
- 05-contract-sema (7b4d316): sözleşme ve hakediş tabloları, yetkili servis, uyarılı özet
- 06-excel-ice-aktarma (da000c7): `buildowl import-xlsx` (v2 ve basit biçim), kuru çalıştırma,
  çift kayıtsız tekrar aktarma, hakediş/sözleşme/birim bazında Excel'e karşı doğrulama

## Kalite
- Testler: 69/69 (yerel, PostgreSQL dahil); altın test (v2 toplamları): geçti — hem calc hem içe aktarma yoluyla
- Basit örnek dosya: 8 sözleşme, 50 hakediş; ÖZET toplamlarıyla fark yok
- ruff / pyright (core ve calc strict) / modül sınırı denetimi: temiz; web: yok (Faz 3)

## Kararlar
- D-013..D-021 açık kararlar; D-022..D-024 hesap; D-025..D-030 şema ve denetim
- D-031..D-035 modül kaydı; D-036..D-041 contract; D-042..D-046 içe aktarma
- D-042: "diğer kesintiler" Excel'de de damga + diğer (D-023 gerekçesi düzeltildi; rakam değişmedi)

## Riskler ve açık konular
- GitHub Actions çalışmıyor (hesap ödemesi/harcama sınırı) → kullanıcı Billing ayarını düzeltmeli
- Ödenen avans ve ÖDEME GİRİŞİ henüz aktarılmıyor → Faz 5 (finance); o zamana kadar özetteki
  avans/ödeme/kalan borç sütunları eksik
- Belge durumu (onay, iptal) ve numaralandırma yok → Faz 1 / 02–04

## Kullanıcıdan beklenenler
- GitHub Billing & plans ayarının düzeltilmesi (CI için)

## Sonraki dönem
- Faz 1 — Platform: 01-kimlik-rol, 02-belge-altyapisi, 03-dosya-deposu, 04-onay-akisi, 05-bildirim
