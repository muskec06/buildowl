# Faz 6 / 01b — Firma ekranları ve belge dosyası

**Oku:** 01a devir notu; core `files.py` (ek hedefi: belge veya proje); web `modules/finance`
(liste/form kalıbı), D-106, D-107.

**Amaç:** Firmalar web'de yönetilir; tedarikçi belgesine dosya eklenir.

**Yapılacaklar**
- Core dosya deposuna kuruluş düzeyi kayıt hedefi (ör. `entity`, `entity_id` + izin modülden):
  projesiz, belgesiz ek; tedarikçi belgesine dosya ekle/indir. Karar DECISIONS'a.
- Web `modules/supplier`: "Firmalar" listesi (rol, kategori, arama, süresi geçen belge rozeti),
  firma oluştur/düzenle (core kart + profil), ayrıntıda ilgili kişiler ve belgeler (geçerlilik
  rozeti, dosya).
- Sözleşme formundaki firma seçicisi aynı kalır; e2e betiğindeki SQL ile firma ekleme kaldırılır,
  firma ekrandan eklenir.
- vitest + e2e.

**Bitti sayılır:** tsc + eslint + vitest + e2e + pytest yeşil; push.

**Kapsam dışı:** değerlendirme (05), dış sicil sorgusu.
