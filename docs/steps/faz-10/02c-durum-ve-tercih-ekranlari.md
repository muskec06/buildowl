# Faz 10 / 02c — "Sistem durumu" ve bildirim tercihleri ekranları

**Oku:** 02a/02b devir notları; `GET /api/v1/admin/status`; `GET/PUT /api/v1/notifications/preferences`; `@/design`.

**Amaç:** Yönetici sunucu durumunu ekranda görsün; her kullanıcı hangi bildirimin hangi kanaldan
(uygulama içi, e-posta) geleceğini seçsin.

**Yapılacaklar**
- Web: yönetici "Sistem durumu" sayfası (bulgular, son yedek, disk, 24 saatlik hata sayısı,
  sürüm, göç); menü/yol yalnız `core.system.read` iznine; i18n.
- Web: "Bildirim tercihleri" (tür × kanal anahtarları; bildirim panelinden bağlantı).
- vitest + e2e.

**Bitti sayılır:** testler ve e2e yeşil.

**Kapsam dışı:** yeni API (gerekmedikçe), harici izleme hizmeti.
