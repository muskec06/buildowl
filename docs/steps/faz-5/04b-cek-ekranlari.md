# Faz 5 / 04b — Çek ekranları, sözleşmede ödemeler, faz kapanışı

**Oku:** faz-5/04a devir notu; finance `cheques.py` uçları.

**Amaç:** Çek takibi web'de; sözleşme ayrıntısında ödemeler; Faz 5'in kapanışı.

**Yapılacaklar**
- Çekler listesi (yön, durum, vade süzgeci, vadesi geçen rozeti) ve kayıt formu; ayrıntıda durum
  geçmişi ve izinli sonraki durumlar (ciro: alan firma + isteğe bağlı ödeme).
- Sözleşme ayrıntısında ödemeler bölümü (finance açıksa; ödemeler listesi `contract` süzgeciyle —
  gerekirse finance liste ucuna `contract_id` süzgeci).
- Uçtan uca: ödeme oluştur → dağıt → onaya gönder → onayla → sözleşme özeti değişir; çek kaydı ve
  durum değişikliği.
- Faz 5 sonu: faz raporu, Faz 6 adım dosyaları (PROJECT.md bölüm 12), STATUS/CLAUDE.md.

**Bitti sayılır:** tsc + eslint + vitest + e2e yeşil; push.

**Kapsam dışı:** mobil özel ekranlar, toplu ödeme içe aktarma.
