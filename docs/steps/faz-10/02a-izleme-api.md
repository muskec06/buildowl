# Faz 10 / 02a — İzleme: denetimler, durum ucu, uygulama içi uyarı

**Oku:** deploy/compose.yml, buildowl/core/backup.py, core/notifications.py; 01 devir notu.

**Amaç:** Tek sunucuda sorun kullanıcıdan önce görülsün: veritabanı/dosya deposu ayakta mı,
göç bekliyor mu, yedek güncel mi, disk doluyor mu, hata oranı arttı mı.

**Yapılacaklar**
- core/ops: saf kurallar (`evaluate`: bulgu kodu + önem) ve olgu toplama (veritabanı, depo,
  göç sürümü, son geçerli yedek, disk boşluğu, son 24 saat 5xx — kalıcı tablo, en iyi çaba).
- `/api/v1/health` veritabanını da denetler (kapalıysa 503, ayrıntı yok);
  `/api/v1/admin/status` (izin `core.system.read`, yönetici).
- `buildowl ops-check [--alert]`: bulguları yazar, kritikse sıfırdan farklı çıkar; `--alert`
  yöneticilere uygulama içi bildirim (`ops.alert`, aynı bulgu 24 saatte bir); compose'da saatlik.
- JSON günlük (istek kimliği, yöntem, yol, durum, süre, kullanıcı/org kimliği; kişisel veri yok),
  `X-Request-ID`; compose günlük döndürme. Eşikler parametre (`ops.*`).
- Testler: kurallar (saf), uçların izinleri, ops-check.

**Bitti sayılır:** testler yeşil.

**Kapsam dışı:** e-posta kanalı, ekran, KURULUM (02b); harici izleme hizmeti, APM.
