# BuildOwl kullanım kılavuzu

Kalın yazılan adlar ekrandaki adlarla aynıdır. Menüde yalnız yetkiniz olan ekranlar görünür; bir
ekranı göremiyorsanız yöneticinize sorun. Denemek için: boş kuruluşa `buildowl demo` komutu kurgusal
bir proje yükler (docs/KURULUM.md).

## Herkes için
- **Proje seçimi:** sol üstteki kutudan çalıştığınız projeyi seçin; bütün ekranlar o projeyi gösterir.
- **Ana sayfa:** projenin özeti. **Pano düzeni** ile kutuları gizleyebilir, sıralayabilirsiniz.
- **Ara veya komut çalıştır** (Ctrl+K): ekrana adıyla gidin; sözleşme, belge veya çek numarasını ya da
  firma adını yazarak kaydı açın. Büyük-küçük harf ve Türkçe harf farkı aranmaz.
- **Bütün projeler:** birden çok projeniz varsa menüde çıkar; sözleşme, hakediş, borç, bütçe, ilerleme ve
  uyarı sayıları yan yanadır. Satıra basınca o proje seçilir.
- **Listeler:** sütun başlığına basınca sıralanır; **Sütunlar** ile sütun seçilir, **Görünümü kaydet**
  ile süzgeçler saklanır, **Excel** ekrandaki süzgeç ve sırayla dosya indirir.
- **Belgenin yolu:** taslak → **Onaya gönder** → onay. Onaylı belge değişmez; hata varsa **Düzelt**
  belgeyi iptal eder ve aynı içerikle yeni taslak açar.
- **Ekler**, **Yorumlar** ve **Geçmiş** her belgenin yanındadır; kimin ne zaman ne yaptığı görülür.
- **Hesabım:** parola, dil, **İki adımlı doğrulama**. Açarken verilen **Kurtarma kodları** bir kez görünür;
  saklayın. Telefon kaybolursa girişte **Telefonum yanımda değil** deyip birini yazın, sonra
  **Bütün oturumları kapat**.
- **Bildirim tercihleri:** hangi olayın uygulamada, hangisinin e-postayla geleceği.
  Çek vadesi, sözleşme bitişi, firma belgesi ve sipariş teslimi yaklaşınca ve geçince birer kez haber gelir.

## Düzenleyici (teknik ofis)
1. **Proje yapısı:** önce **Konumlar** (blok, kat) ve **İş kalemleri** girilir.
2. **Firmalar** → **Yeni firma**; belge ve sigorta tarihleri girilirse süresi dolmadan uyarı çıkar.
3. **Sözleşmeler** → **Yeni sözleşme**. Oranlar boş bırakılırsa projenin oranları geçerlidir.
4. Sözleşmenin içinde **Hakediş ekle**: brüt tutarı yazın; kesintiler, KDV ve ödenecek tutar
   kendiliğinden hesaplanır, **Hesap dökümü** her satırın nereden geldiğini gösterir.
5. Ek iş, teminat iadesi ve kesin hesap sözleşmenin **Kapanış** bölümündedir.
6. **Maliyet** → **Bütçeler** → **Yeni bütçe**: tutarları elle girin veya Excel'den okutun. Bütçeyi ve
   sözleşmeyi **aynı gider türüne** yazın: sözleşme "İnşaat"a, bütçe alt türlere yazılırsa ikisi
   karşılaştırılamaz ve bitiş tahmini olduğundan yüksek çıkar. Böyle bir
   durum varsa maliyet ekranı olası fazlalığı ayrıca yazar.
7. **İş programı** → **Aktivite ekle**; onaylanan plan **Temel planı kaydet** ile dondurulur.

## Onaylayıcı
1. **Onaylar** size düşen belgeleri listeler; başlığa basınca belge açılır.
2. **Onayla** veya **Reddet**. Reddederken neden yazılır, belge taslağa döner.
3. Tutara göre birden çok onay adımı varsa belge sırayla ilerler; sırası gelmeyen belge listede çıkmaz.
4. **Vekâlet:** izindeyken **Vekil seç** ile tarih aralığı verin. Vekil yalnız sizin onaylayabileceğiniz
   belgeleri onaylar; belgede ve geçmişte sizin adınıza yapıldığı görünür. Yönetici başkası adına da
   vekil seçebilir. Dönünce **Bitir**.

## Finans
1. **Ödemeler** → **Yeni ödeme**: firmayı seçince açık borçları (hakediş, avans, sipariş, gider)
   listelenir; ödemeyi bunlara dağıtın.
2. **Çekler** → **Yeni çek**; ödendiğinde, ciro edildiğinde veya karşılıksız çıktığında
   **Durum değiştir**. Vadesi gelmemiş çekle yapılan ödeme nakit akışında "planlanan" görünür.
3. **Giderler** → **Yeni gider**: sözleşmesi ve siparişi olmayan harcamalar.
4. **Ana sayfa** üzerindeki **Nakit akışı** aylara ve neye ödendiğine göre dökülür.

## Satınalma
1. **Satın alma** → **Yeni talep**; onaylanınca içinde **Teklif ekle**. Teklifler yan yana karşılaştırılır.
2. Seçilen tekliften veya doğrudan **Siparişler** → **Yeni sipariş**.
3. Mal geldikçe siparişte **Teslim gir**; geciken sipariş listede işaretlenir.
4. İş bitince firmayı **Firmalar** ekranında **Değerlendir**.

## Şantiye (telefon)
1. **Fotoğraf yükle:** konum ve iş kalemi seçin. Bağlantı yoksa fotoğraf telefonda bekler
   (**Gönderilmeyi bekleyenler**) ve bağlantı gelince gider.
2. **Günlük raporlar** → **Yeni rapor:** hava, ekip, makine, yapılan iş. **İlerleme ekle** ile iş
   kaleminin o güne kadarki toplam yüzdesi girilir; **İlerleme** ekranı onaylı raporlardan oluşur.
3. **Eksik işler** → **Eksik iş aç:** fotoğraf, sorumlu firma, son tarih. Giderilince durumu
   değiştirilir; kapatmayı yetkili kişi yapar.
4. Şantiye rolü tutarları görmez.

## Yönetici
1. **Yönetim** → **Kullanıcı ekle**: rol bütün projelerde geçerlidir; tek projede çalışana
   **Proje rolü ekle**.
2. Aynı ekranda projeler, gider türleri, oranlar, onay kuralları ve modüller yönetilir. Kullanılmış
   gider türü silinmez.
3. **Sistem durumu:** yedek, disk ve hata sayısı. Kırmızı satır varsa sunucudan sorumlu kişiye iletin.
4. **Denetim kaydı:** kim, ne zaman, neyi değiştirdi. Kişi, kayıt türü ve tarihle daraltın; **Excel**
   ile indirin. Kayıt silinemez; parolalar görünmez.
5. Kullanıcının hem telefonu hem kurtarma kodu yoksa kullanıcı kaydından iki adımlı doğrulamayı sıfırlayın.

## Sık sorulanlar
- **"Onaya gönder" görünmüyor:** belge taslak değildir veya yazma yetkiniz yoktur.
- **Tutarlar görünmüyor:** rolünüzde tutar görme izni yoktur.
- **Tutar beklediğimden farklı:** hakedişte **Hesap dökümü**ne bakın; oran sözleşmeden gelir.
