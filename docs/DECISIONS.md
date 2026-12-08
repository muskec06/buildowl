# Kalıcı kararlar

Her oturum okur. Tek satır: `D-NNN | tarih | adım | karar | gerekçe`.
Değişen karar silinmez, sonuna "→ D-MMM ile değişti" eklenir.

| No | Tarih | Adım | Karar | Gerekçe |
| --- | --- | --- | --- | --- |
| D-001 | 2026-12-08 | planlama | Yığın önerisi: Python 3.12/uv, FastAPI, PostgreSQL 16, SQLAlchemy 2 + Alembic; React/TS/Vite/Tailwind, PWA; Docker Compose (kullanıcı onayı bekliyor) | SunOwl ile aynı araç ve oturum düzeni |
| D-002 | 2026-12-08 | planlama | Frappe/ERPNext kullanılmaz; belge durumu, numara, onay, liste/form kalıpları core'da bir kez yazılır | Özel hesap mantığı orada da yazılır; kurulum ağır; lisans ürünleşmeyi kısıtlar |
| D-003 | 2026-12-08 | planlama | Modüler monolit: core + calc + modules/<ad>; modüller manifest ile kaydolur, olaylarla haberleşir | Yeni modül çekirdeğe dokunmadan eklenir; tek dağıtım |
| D-004 | 2026-12-08 | planlama | Ortak boyutlar core'da: Party, CostCode, Location, WorkItem | Şantiye, iş planı, maliyet birlikte raporlanır |
| D-005 | 2026-12-08 | planlama | Ödeme her zaman ayrı kayıt; hakediş/sipariş/avansa Allocation ile dağıtılır; çek ödemenin aracıdır | Sonradan eklemesi en pahalı yapı |
| D-006 | 2026-12-08 | planlama | Para Decimal, 2 hane, ROUND_HALF_UP; tüm tutarlar calc'tan; v2 Excel toplamları altın test | Excel ile birebir doğruluk |
| D-007 | 2026-12-08 | planlama | Kimlik: yerel giriş + TOTP, AuthProvider arayüzü; OIDC Faz 10 | Firmada kurumsal hesap altyapısı yok |
| D-008 | 2026-12-08 | planlama | Kurulum: bulutta tek sunucu, sağlayıcıya özgü hizmet yok; dosyalar S3 uyumlu arayüz | İleride firma sunucusuna taşınabilir |
| D-009 | 2026-12-08 | planlama | Mobil önerisi: duyarlı web + PWA + çevrimdışı kuyruk; mağaza paketi Capacitor ile Faz 12 (kullanıcı onayı bekliyor) | Tek kod tabanı |
| D-010 | 2026-12-08 | planlama | Ekranlardan önce tasarım sistemi ve bileşen vitrini; kullanıcı onayından sonra ekranlar | Tutarlı ve profesyonel arayüz |
| D-011 | 2026-12-08 | planlama | Asistan salt okunur; rakam üretmez, manifestteki araçları kullanıcının oturumuyla çağırır; LLMProvider arayüzü | Doğruluk, yetki, sağlayıcı bağımsızlığı |
| D-012 | 2026-12-08 | planlama | Muhasebe (resmi defter, e-fatura), stok, bordro kapsam dışı; gerekirse dış yazılımla API/dosya | Kapsamı sınırlamak |
