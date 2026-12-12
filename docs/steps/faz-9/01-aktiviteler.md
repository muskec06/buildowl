# Faz 9 / 01 — Modül schedule: iş kalemleri ve aktiviteler

**Oku:** Faz 8 son devir notları (04a/04b ilerleme); PROJECT.md bölüm 5 ("Activity", `WorkItem`),
bölüm 2 (schedule satırı); D-121.

**Amaç:** Proje iş kalemlerini yönetmek ve iş planının aktivitelerini (bağımlılıklarla) tutmak.

**Yapılacaklar**
- core: iş kalemi yazma uçları (ekle/düzelt/sil; ağaç, kod, birim, plan miktarı, ağırlık;
  kullanılan kalem silinmez) ve basit yönetim ekranı (proje ayarlarında). Konum için aynısı.
- Modül `schedule` (`uv run buildowl new-module schedule`): `schedule_activity` (ad, iş kalemi,
  planlanan başlangıç/bitiş, süre (iş günü), ağırlık, temel plan başlangıç/bitiş, gerçekleşen
  başlangıç/bitiş), `schedule_dependency` (FS/SS/FF + gecikme; döngü reddedilir).
- calc `schedule.py`: iş günü takvimi (hafta sonu + resmî tatil parametresi), ileri hesap
  (bağımlılıklardan erken başlangıç), kritik yol; altın testlere dokunmaz.
- Temel plan: "temel planı kaydet" anlık kopya (yeniden kaydetmek denetim kaydına girer).
- Uçlar + testler (calc + API). İzinler `schedule.read`, `schedule.write`.

**Bitti sayılır:** iş kalemi ve aktiviteler API'den yönetilir, kritik yol hesaplanır; push.

**Kapsam dışı:** Gantt ekranı (02), eğriler (03), MS Project içe aktarma (04); kaynak yükleme.
