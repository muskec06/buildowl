# Faz 21 / 01 — Vade ve süre hatırlatmaları

**Amaç:** Çek vadesi, sözleşme bitişi, firma belgesi ve sipariş teslimi gözden kaçmasın.

**Yapılacaklar**
- Modüller yaklaşan ve geciken işlerini manifestteki sağlayıcıyla bildirir; çekirdekte modül adı geçmez.
- `buildowl remind`: ilgili yazma izni olan kişiye tür başına tek bildirim; aynı kayıt aynı aşamada bir kez.
- Kaç gün önce haber verileceği yönetim ayarlarında; kişi bildirimi kanal kanal kapatabilir.

**Bitti sayılır:** tekrar çalıştırmak bildirim üretmez; tarih değişirse yeniden haber verir; yetkisi olmayana gitmez; testler yeşil.

**Kapsam dışı:** SMS; dış takvim.
