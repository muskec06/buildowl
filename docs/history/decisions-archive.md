# Arşivlenmiş kararlar

DECISIONS.md'den taşınan, sonradan değişmiş kararlar.

| D-023 | 2026-12-08 | 02-hesap-cekirdegi | Özetteki "diğer kesintiler (damga dahil)" = Σ damga + Σ diğer kesinti; Excel yalnız damgayı topluyor | Başlığın anlamı; v2'de diğer kesinti boş, altın toplamlar değişmez → D-042 ile düzeltildi |
| D-059 | 2026-12-09 | 02-belge-altyapisi | Excel'den gelen kayıtlar taslak belge olarak oluşur; geçmiş hakedişlerin topluca onaylanması 04-onay-akisi'nde karara bağlanır | Onay kuralları henüz yok | → D-070 ile karara bağlandı
Değişen karar silinmez, sonuna "→ D-MMM ile değişti" eklenir.
| D-001 | 2026-12-08 | planlama | Yığın önerisi: Python 3.12/uv, FastAPI, PostgreSQL 16, SQLAlchemy 2 + Alembic; React/TS/Vite/Tailwind, PWA; Docker Compose → D-013 ile onaylandı | SunOwl ile aynı araç ve oturum düzeni |
| D-009 | 2026-12-08 | planlama | Mobil önerisi: duyarlı web + PWA + çevrimdışı kuyruk; mağaza paketi Capacitor ile Faz 12 → D-020 ile onaylandı | Tek kod tabanı |
| D-044 | 2026-12-09 | 06-excel-ice-aktarma | Tekrar içe aktarma anahtarı: sözleşme (proje, sıra no); hakediş (sözleşme, dönem, hakediş no) — no yoksa (dönem, brüt). Var olan kayıt değiştirilmez, fark "conflict" olarak raporlanır; doğrulama başarısızsa CLI geri alır | Çift kayıt yok; onaylı belge değiştirilmez kuralına uyum |
| D-069 | 2026-12-09 | 04-onay-akisi | Kuralları `core.approvals.manage` (admin) yönetir; tür bazında tüm kurallar birlikte değiştirilir; bilinmeyen rol/tür reddedilir | Basit, denetlenebilir |
| D-132 | 2026-12-13 | faz-11/01a-arac-katmani-cekirdek | Asistan ayrı modül (`assistant`), kendi tablosu yok; izin `assistant.use` (tüm temel roller); kuruluş parametreleri `assistant.enabled` (varsayılan kapalı), `assistant.mask_parties` (varsayılan açık), `assistant.daily_limit_user`=30, `assistant.daily_limit_org`=300 (soru/gün), `assistant.max_rows`=50. Araçlar yalnız `core.tools.call_tool` ile kullanıcının yetkisiyle çağrılır; sağlayıcıya giden çıktı JSON, listeler kesilir (kesilen yer bildirilir), firma adları (core_party, ≥3 karakter) `Firma-N` takma adıyla gider, yanıtta ve argümanda geri çevrilir | Gizlilik varsayılan; rakamlar ve yetki araçtan, model yalnız seçer ve anlatır (kendi tablosu yok → D-134 ile değişti) |
