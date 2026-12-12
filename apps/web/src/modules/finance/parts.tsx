import { Badge, formatDate, type Tone } from "@/design";
import { useI18n, type Locale, type MessageKey } from "@/i18n";

type Translate = (key: MessageKey) => string;

/** "Sözleşme 12 — Hakediş 30.11.2026 (3)" / "Sözleşme 12 — Avans" /
 * "Sözleşme 12 — Teminat iadesi 10.12.2026" / "Sipariş SPR-2026-0001" /
 * "Gider GDR-2026-0001". */
export function targetLabel(
  t: Translate,
  locale: Locale,
  x: {
    kind: "claim" | "advance" | "retention" | "purchase_order" | "expense";
    contract_no?: string | null;
    period_end?: string | null;
    claim_no?: string | null;
    order_no?: string | null;
    expense_no?: string | null;
  },
): string {
  if (x.kind === "purchase_order") return `${t("payment.alloc.order")} ${x.order_no ?? "?"}`;
  if (x.kind === "expense") return `${t("payment.alloc.expense")} ${x.expense_no ?? "?"}`;
  const contract = `${t("contract.doc.contract")} ${x.contract_no ?? "?"}`;
  if (x.kind === "advance") return `${contract} — ${t("payment.alloc.advance")}`;
  const period = x.period_end ? ` ${formatDate(x.period_end, locale)}` : "";
  if (x.kind === "retention") return `${contract} — ${t("payment.alloc.retention")}${period}`;
  const no = x.claim_no ? ` (${x.claim_no})` : "";
  return `${contract} — ${t("payment.alloc.claim")}${period}${no}`;
}

/** "-12.30" <-> "12.30" for sums with sumMoney. */
export function negate(value: string): string {
  if (!value) return "0";
  return value.startsWith("-") ? value.slice(1) : `-${value}`;
}

export type ChequeStatus = "portfolio" | "issued" | "endorsed" | "paid" | "returned" | "bounced";
export const CHEQUE_STATUSES: ChequeStatus[] = ["portfolio", "issued", "endorsed", "paid", "returned", "bounced"];

const CHEQUE_TONE: Record<ChequeStatus, Tone> = {
  portfolio: "brand",
  issued: "brand",
  endorsed: "neutral",
  paid: "success",
  returned: "neutral",
  bounced: "danger",
};

/** Cheque status with its overdue mark (label + tone; never colour alone). */
export function ChequeStatusBadge({ status, overdue = false }: { status: ChequeStatus; overdue?: boolean }) {
  const { t } = useI18n();
  return (
    <span className="inline-flex flex-wrap gap-1">
      <Badge tone={CHEQUE_TONE[status]}>{t(`cheque.status.${status}`)}</Badge>
      {overdue && <Badge tone="warning">{t("cheque.overdue")}</Badge>}
    </span>
  );
}
