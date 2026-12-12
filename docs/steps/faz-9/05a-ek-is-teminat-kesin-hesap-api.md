# Faz 9 / 05a — Ek iş, teminat iadesi, kesin hesap (contract + calc + API)

**Oku:** Faz 2 devir notları (contract), PROJECT.md bölüm 6 (hakediş formülü, teminat), D-080.

**Amaç:** Sözleşme yaşam döngüsünün sonu (arka uç): ek iş onayı, teminat iadesi ve kesin hesap.

**Yapılacaklar**
- calc/closeout: ek iş toplamı, iade edilebilir teminat, kesin hesap rakamları; altın test geçer.
- contract: üç belge türü (EKI ek iş emri, TIA teminat iadesi, KHS kesin hesap) ve tabloları;
  onaylı ek iş güncel bedeli artırır/azaltır (sözleşme satırı değişmez); onaylı iade finance
  ödeme hedefi (`retention`); canlı kesin hesap yeni hakediş/ek işi ve iptallerini durdurur,
  onaylı kesin hesap sözleşmeyi "kapandı" yapar.
- API: `GET /contracts/{id}/closeout`, oluşturma ve gönderme uçları; testler.

**Bitti sayılır:** servis + API testleri, altın test, sınır denetimi yeşil.

**Kapsam dışı:** ekranlar ve e2e (05b), muhasebe kaydı, e-fatura.
