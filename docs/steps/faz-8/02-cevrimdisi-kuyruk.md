# Faz 8 / 02 — Çevrimdışı kuyruk

**Oku:** 01 devir notu; PROJECT.md bölüm 9 ("Çevrimdışı"); `apps/web` PWA yapılandırması;
`core/api/common.py` (`IdempotencyDep`).

**Amaç:** Bağlantı yokken şantiye kayıtlarının cihazda kuyruğa alınıp bağlantı gelince
`Idempotency-Key` ile gönderilmesi.

**Yapılacaklar**
- Web: IndexedDB kuyruğu (istek, anahtar, deneme sayısı, son hata); çevrimiçi olunca sırayla
  gönderim, 4xx'te kullanıcıya gösterilir (kuyrukta bekler), 5xx/ağda geri çekilmeli yeniden deneme.
- Fotoğraf yükleme kuyruğa bağlanır (dosya Blob olarak saklanır); kabukta kuyruk göstergesi
  (bekleyen sayı, hata).
- Service worker: kabuk ve referans verileri (proje, konum, iş kalemi, gider türü) önbelleği.
- Testler: kuyruk birim testleri (sahte ağ), e2e çevrimdışı senaryo (Playwright `offline`).

**Bitti sayılır:** çevrimdışı çekilen fotoğraf bağlantı gelince bir kez yüklenir; push.

**Kapsam dışı:** günlük rapor/ilerleme ekranları (03, 04 kuyruğu kullanır).
