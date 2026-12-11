# Faz 5 / 04b — Çek ekranları, sözleşmede ödemeler

**Oku:** faz-5/04a devir notu; finance `cheques.py` uçları.

**Amaç:** Çek takibi web'de; sözleşme ayrıntısında ödemeler.

**Yapılacaklar**
- Çekler listesi (yön, durum, vade süzgeci, vadesi geçen rozeti) ve kayıt formu; ayrıntıda durum
  geçmişi ve izinli sonraki durumlar (ciro: alan firma + isteğe bağlı ödeme). Menüde "Çekler".
- Sözleşme ayrıntısında ödemeler bölümü (finance açıksa): web'de modül bölüm yuvası
  (`MODULE_SECTIONS`, `app/Slot`), finance ödeme liste ucuna `contract_id` süzgeci.
- vitest: çek listesi/formu/ayrıntısı, sözleşme ayrıntısında bölüm (izin yoksa görünmez).

**Bitti sayılır:** tsc + eslint + vitest + pytest yeşil; push.

**Kapsam dışı:** e2e ve faz kapanışı (04c), mobil özel ekranlar, toplu ödeme içe aktarma.
