# Faz 4 / 03 — Sürüm yükseltme ve geri dönüş

**Oku:** PROJECT.md bölüm 7 "İşletim" (grep); faz-4/01 ve 02 devir notları.

**Amaç:** Güvenli sürüm geçişi: başarısızlıkta önceki imaja ve yedeğe dönüş.

**Yapılacaklar**
- Sürüm etiketli imaj (`buildowl:<sürüm>`), sürüm `/api/v1/health`'te görünür.
- `deploy/upgrade.sh <sürüm>`: yedek al (02) → yeni imaj → `migrate` → sağlık denetimi;
  başarısızsa önceki imaj + yedekten geri yükleme. Geri göç yazılmaz.
- Sürüm notu şablonu (docs/releases/), pilot kullanıcıya duyuru metni.
- Faz 4 sonu: STATUS'ta Faz 4 tamam, Faz 5 adım dosyaları (PROJECT.md bölüm 12), faz raporu.

**Bitti sayılır:** iki sürüm arasında yükseltme ve bilinçli bozulan sürümde geri dönüş yerelde
denenir (betik testi); push.

**Kapsam dışı:** sıfır kesintili dağıtım, çoklu sunucu, izleme ve uyarı (Faz 10).
