# Faz 3 / 01 — Tasarım sistemi

**Oku:** PROJECT.md bölüm 8 (tamamı); D-001 (web yığını); CLAUDE.md "Arayüz metni" kuralı.

**Amaç:** Ekranlardan önce tasarım tokenları ve bileşen seti; kullanıcı onayı.

**Yapılacaklar**
- `apps/web` iskeleti: React + TypeScript + Vite, pnpm, Tailwind, ESLint/Prettier, Vitest;
  `tsc --noEmit` ve `vitest run` komutları; CI'ye web işi.
- `apps/web/src/design`: tokenlar (renk, tipografi, boşluk, köşe, gölge; açık/koyu tema; marka
  rengi tek token), Radix tabanlı bileşenler (Button, Input, Select, Dialog, Tabs, Badge, Toast,
  Tooltip, Table kabuğu, Skeleton, EmptyState, MoneyText, DateText), lucide ikonlar.
- i18n altyapısı (tr varsayılan, en); `apps/web/src/i18n/{tr,en}.json`; anahtar eşitliği testi;
  para/tarih biçimi tr-TR, Europe/Istanbul.
- "Bileşen vitrini" sayfası: tüm bileşenler, iki tema, iki yoğunluk, örnek liste ve form.
- Erişilebilirlik: klavye ile gezinme, kontrast AA denetimi (otomatik test).

**Bitti sayılır:** vitrin çalışır, ekran görüntüleri kullanıcıya gösterilir; tsc + vitest temiz;
push. **Ekranlara (03-04+) kullanıcı onayından sonra geçilir** (onay gelmezse adım "yarım").

**Kapsam dışı:** Kabuk ve gerçek ekranlar (02+), API istemcisi (02/03).
