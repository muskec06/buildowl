import { Badge, Card, DateText, MoneyText, PrintFields, PrintTable } from "@/design";
import { useI18n, type MessageKey } from "@/i18n";

import type { Schemas } from "@/api/client";

export type ClaimCalc = Schemas["ClaimCalcOut"];

/** Calc lines in Excel's order: gross, deductions, net, taxes, payable. */
const LINES: { key: keyof ClaimCalc; strong?: boolean; deduction?: boolean }[] = [
  { key: "gross", strong: true },
  { key: "retention", deduction: true },
  { key: "overhead", deduction: true },
  { key: "advance_offset", deduction: true },
  { key: "barter", deduction: true },
  { key: "stamp", deduction: true },
  { key: "other", deduction: true },
  { key: "total_deductions" },
  { key: "net", strong: true },
  { key: "vat" },
  { key: "withholding", deduction: true },
  { key: "payable", strong: true },
];

/** Warning code -> i18n key (claim-order warnings vs contract warnings from calc). */
export function warningKey(code: string): MessageKey {
  return (code.startsWith("claim_") ? `claim.warning.${code}` : `contract.warning.${code}`) as MessageKey;
}

export function Warnings({ codes }: { codes: string[] }) {
  const { tx } = useI18n();
  if (codes.length === 0) return null;
  return (
    <ul className="flex flex-wrap gap-2" aria-label={tx("claim.warnings")}>
      {codes.map((w) => (
        <li key={w}>
          <Badge tone="warning">{tx(warningKey(w))}</Badge>
        </li>
      ))}
    </ul>
  );
}

/** Paper copy: contract, period and the same calc lines as on screen. */
export function ClaimPrint({ claim, contract }: { claim: Schemas["ClaimOut"]; contract?: Schemas["ContractOut"] }) {
  const { t } = useI18n();
  return (
    <>
      <PrintFields
        items={[
          { label: t("contract.doc.contract"), value: claim.contract_number },
          { label: t("contract.field.contract_date"), value: contract?.contract_date && <DateText value={contract.contract_date} /> },
          { label: t("contract.field.amount"), value: contract && <MoneyText value={contract.amount} /> },
          { label: t("claim.field.period_end"), value: <DateText value={claim.period_end} /> },
          { label: t("claim.field.claim_no"), value: claim.claim_no },
        ]}
      />
      <PrintTable
        columns={[{ label: t("claim.calc.title") }, { label: t("print.amount"), numeric: true }]}
        rows={LINES.map(({ key, strong }) => ({
          key,
          strong: strong || key === "total_deductions",
          cells: [
            key === "other" && claim.other_note ? `${t("claim.calc.other")} (${claim.other_note})` : t(`claim.calc.${key}` as MessageKey),
            <MoneyText key="v" value={claim[key]} />,
          ],
        }))}
      />
      <PrintFields items={[{ label: t("claim.field.note"), value: claim.note }]} />
    </>
  );
}

/** The calculated claim (preview or saved); `pending` dims it while a new preview loads. */
export function ClaimBreakdown({ calc, title, pending }: { calc: ClaimCalc | null; title: string; pending?: boolean }) {
  const { t } = useI18n();
  return (
    <Card title={title}>
      {calc === null ? (
        <p className="text-sm text-fg-muted">{t("claim.preview.waiting")}</p>
      ) : (
        <dl className={pending ? "opacity-60 transition-opacity" : undefined} aria-busy={pending || undefined}>
          {LINES.map(({ key, strong, deduction }) => (
            <div
              key={key}
              className={`flex items-baseline justify-between gap-4 border-b border-border py-1.5 last:border-b-0 ${strong ? "font-semibold" : "text-sm"}`}
            >
              <dt className={deduction ? "pl-3 text-fg-muted" : "text-fg"}>{t(`claim.calc.${key}` as MessageKey)}</dt>
              <dd data-calc={key}>
                <MoneyText value={calc[key]} />
              </dd>
            </div>
          ))}
        </dl>
      )}
    </Card>
  );
}
