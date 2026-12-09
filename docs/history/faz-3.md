# Faz 3 — Web temel: eski devir notları

### 01-tasarim-sistemi — tamam, onay bekliyor (cd318a4)
- Ne var: apps/web (Vite + React 19 + Tailwind 4), src/design (tokens.ts `palettes`/`cssVariables`/`contrastRatio`, format.ts `formatMoney`/`formatDecimal`/`formatPercent`/`formatDate`, components: Button, Field/Input/Textarea, Select/Dialog/Tabs/Tooltip, Badge/StatusBadge, Toast `useToast`, Table/Th/Td/Tr, Skeleton/EmptyState/Card, MoneyText/PercentText/DateText, `DesignProvider`), src/i18n (`I18nProvider`, `useI18n`, tr/en), showcase; ekran görüntüleri docs/design/
- Sonraki adımın kullanacağı: yalnız `@/design` dışa aktarımları; metinler `t("...")`; tutarlar `MoneyText` (null = maskeli)
- Çalıştır: cd apps/web && pnpm test && pnpm dev
- Karar: D-084, D-085
- Açık/sorun: tarih girişi tarayıcı yerelini kullanıyor (03'te tr-TR tarih alanı); vitrin kullanıcı onayı
