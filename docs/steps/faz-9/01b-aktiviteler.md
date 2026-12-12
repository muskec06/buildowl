# Faz 9 / 01b — Modül schedule: aktiviteler ve kritik yol

**Oku:** 01a devir notu; PROJECT.md bölüm 5 ("Activity"), bölüm 2 (schedule satırı).

**Amaç:** İş planının aktivitelerini bağımlılıklarla tutmak ve tarihlerini hesaplamak.

**Yapılacaklar**
- Modül `schedule` (`uv run buildowl new-module schedule`): `schedule_activity` (ad, iş kalemi,
  planlanan başlangıç/bitiş, süre (iş günü), ağırlık, temel plan başlangıç/bitiş, gerçekleşen
  başlangıç/bitiş), `schedule_dependency` (FS/SS/FF + gecikme; döngü reddedilir).
- calc `schedule.py`: iş günü takvimi (hafta sonu + resmî tatil parametresi), ileri hesap
  (bağımlılıklardan erken başlangıç), geri hesap ve kritik yol; altın testlere dokunmaz.
- Temel plan: "temel planı kaydet" anlık kopya (yeniden kaydetmek denetim kaydına girer).
- Uçlar + testler (calc + API). İzinler `schedule.read`, `schedule.write`.

**Bitti sayılır:** aktiviteler API'den yönetilir, kritik yol hesaplanır; push.

**Kapsam dışı:** Gantt ekranı (02), eğriler (03), MS Project içe aktarma (04); kaynak yükleme.
