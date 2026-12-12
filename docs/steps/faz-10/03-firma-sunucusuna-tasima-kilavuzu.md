# Faz 10 / 03 — Firma sunucusuna taşıma kılavuzu ve faz kapanışı

**Oku:** docs/KURULUM.md, deploy/install.sh, deploy/upgrade.sh; Faz 4 devir notları; 01–02
devir notları; PROJECT.md bölüm 12 (Faz 11 satırı).

**Amaç:** Pilot kurulumdan firmanın kendi sunucusuna kayıpsız geçiş; Faz 10'u kapatmak.

**Yapılacaklar**
- `docs/TASIMA.md`: ön koşullar, yedek al → yeni sunucuya kur → geri yükle → doğrula
  (kayıt sayıları, altın toplamlar, dosya sayısı) → DNS geçişi → eski sunucuyu salt-okunur yap.
- `buildowl verify-restore` komutu: veritabanı ve dosya deposu tutarlılığı (eksik dosya,
  sayımlar, göç sürümü) özet raporu; testleri.
- Tatbikat: scripts ile geçici iki veritabanı arasında taşıma testi (yavaş test işaretli).
- Faz 10 raporu; Faz 11 adım dosyaları; STATUS/CLAUDE.md faz güncellemesi.

**Bitti sayılır:** tatbikat testi yeşil; kılavuz, rapor ve Faz 11 adım dosyaları push edildi.

**Kapsam dışı:** çok sunuculu / yüksek erişilebilir kurulum.
