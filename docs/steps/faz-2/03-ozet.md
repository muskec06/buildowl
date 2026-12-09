# Faz 2 / 03 — Özet ve uyarılar

**Oku:** PROJECT.md bölüm 6 (sözleşme özeti, uyarılar), bölüm 10 (asistan araçları); D-024.

**Amaç:** Proje ve birim düzeyinde sözleşme özeti, aylık hakediş akışı ve uyarılar; asistanın
ileride çağıracağı salt okunur araç biçiminde.

**Yapılacaklar**
- `summarize_contract` toplamları: proje, birim, taraf kırılımı; aylık brüt/ödenecek akışı.
- Uyarı listesi (kod + bağlam) tüm sözleşmeler için; süresi geçenler.
- Manifestte salt okunur araç tanımı (`tools`): ad, girdi şeması, çıktı şeması; aynı fonksiyon
  hem API ucu hem araç olarak çalışır, soran kullanıcının yetkisiyle.
- Yalnız onaylı (ve isteğe bağlı bekleyen) belgeler toplamlara girer; seçenek açık parametre.
- Altın test: v2 toplamları bu uçlardan da birebir.

**Bitti sayılır:** özet uçları + araç kaydı testli; altın toplamlar API'den doğrulanır; Faz 2 sonu:
STATUS'ta Faz 2 tamam, Faz 3 adım dosyaları, faz raporu; push.

**Kapsam dışı:** Pano ekranı (Faz 3/06), asistan sağlayıcısı (Faz 11), maliyet (Faz 7).
