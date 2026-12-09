import { formatDate } from "@/design";
import type { Locale, MessageKey } from "@/i18n";

type Translate = (key: MessageKey) => string;

/** "Sözleşme 12 — Hakediş 30.11.2026 (3)" / "Sözleşme 12 — Avans". */
export function targetLabel(
  t: Translate,
  locale: Locale,
  x: { kind: "claim" | "advance"; contract_no?: string | null; period_end?: string | null; claim_no?: string | null },
): string {
  const contract = `${t("contract.doc.contract")} ${x.contract_no ?? "?"}`;
  if (x.kind === "advance") return `${contract} — ${t("payment.alloc.advance")}`;
  const period = x.period_end ? ` ${formatDate(x.period_end, locale)}` : "";
  const no = x.claim_no ? ` (${x.claim_no})` : "";
  return `${contract} — ${t("payment.alloc.claim")}${period}${no}`;
}

/** "-12.30" <-> "12.30" for sums with sumMoney. */
export function negate(value: string): string {
  if (!value) return "0";
  return value.startsWith("-") ? value.slice(1) : `-${value}`;
}
