import type { Schemas } from "@/api/client";
import { Card, MoneyText } from "@/design";
import { useI18n } from "@/i18n";

type Mismatch = Schemas["MismatchOut"];

/** Contracts and their budget sit on different levels of the cost code tree, so the forecast
    counts both. Says where and how to put it right; nothing when there is none. */
export function Mismatches({ items }: { items: Mismatch[] | undefined }) {
  const { t, tx } = useI18n();
  if (!items || items.length === 0) return null;
  return (
    <Card title={t("cost.mismatch.title")}>
      <div className="space-y-2 text-sm" role="note" data-testid="mismatches">
        <p className="text-fg">{t("cost.mismatch.body")}</p>
        <ul className="list-disc space-y-1 pl-5">
          {items.map((m) => (
            <li key={m.code}>
              {tx("cost.mismatch.item", {
                code: `${m.code} ${m.name}`,
                budget: m.budget_codes.map((c) => c.code).join(", "),
              })}{" "}
              <strong>
                <MoneyText value={m.overlap} />
              </strong>
            </li>
          ))}
        </ul>
        <p className="text-fg-muted">{t("cost.mismatch.fix")}</p>
      </div>
    </Card>
  );
}
