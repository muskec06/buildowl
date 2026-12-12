# Faz 10 / 02 — İzleme ve uyarı

**Oku:** deploy/compose.yml, deploy/install.sh, docs/KURULUM.md; Faz 4 devir notları (yedek).

**Amaç:** Tek sunucuda sorun kullanıcıdan önce görülsün: servis ayakta mı, yedek alındı mı,
disk doluyor mu, hata oranı arttı mı.

**Yapılacaklar**
- API: `/api/v1/health` ayrıntısı (veritabanı, dosya deposu, göç sürümü) ve yönetici için
  `/api/v1/admin/status` (son yedek zamanı/boyutu, disk doluluğu, son 24 saat 5xx sayısı,
  kuyruk/bildirim gecikmesi).
- Yapılandırılmış JSON günlük (istek kimliği, kullanıcı/org kimliği; kişisel veri yok) ve
  günlük döndürme (compose).
- Uyarı: eşik aşılınca yöneticilere e-posta (Faz 1 bildirim altyapısı); eşikler parametre.
  Zamanlayıcı compose içinde (cron kabı); `buildowl ops-check` komutu tek seferlik denetim.
- Web: yönetici "Sistem durumu" sayfası (`@/design` bileşenleri).
- Testler: denetim kuralları (saf fonksiyon), uç izinleri.

**Bitti sayılır:** testler yeşil; KURULUM.md'de izleme ve uyarı ayarı var.

**Kapsam dışı:** harici izleme hizmeti (ücretli/dış hizmet — kullanıcıya sorulur), APM.
