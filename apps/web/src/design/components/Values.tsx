import { useI18n } from "@/i18n";

import { formatDate, formatDateTime, formatMoney, formatPercent } from "../format";

/** Money from the API (Decimal string); `null` = masked (no amount permission). */
export function MoneyText({ value, currency = "₺" }: { value: string | null; currency?: string }) {
  const { locale, t } = useI18n();
  if (value === null) {
    return (
      <span className="text-fg-muted" title={t("common.hidden_amount")} aria-label={t("common.hidden_amount")}>
        •••
      </span>
    );
  }
  const negative = value.trim().startsWith("-");
  return (
    <span className={negative ? "whitespace-nowrap tabular-nums text-danger" : "whitespace-nowrap tabular-nums"}>
      {formatMoney(value, locale, currency)}
    </span>
  );
}

export function PercentText({ value }: { value: string }) {
  const { locale } = useI18n();
  return <span className="tabular-nums">{formatPercent(value, locale)}</span>;
}

/** Calendar date ("2026-11-30") or UTC timestamp shown in Europe/Istanbul. */
export function DateText({ value }: { value: string | null }) {
  const { locale } = useI18n();
  if (!value) return <span className="text-fg-muted">—</span>;
  const text = value.length > 10 ? formatDateTime(value, locale) : formatDate(value, locale);
  return <time dateTime={value} className="whitespace-nowrap">{text}</time>;
}
