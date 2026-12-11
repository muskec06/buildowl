import { Link } from "react-router";

import type { WidgetProps } from "@/app/dashboard/types";
import { MoneyText, Skeleton, Stat } from "@/design";
import { useI18n } from "@/i18n";

import { useProjectCost } from "./Summary";

/** Cost tile: budget, forecast at completion and variance of the project (VAT excluded). */
export function CostSummary({ projectId }: WidgetProps) {
  const { t } = useI18n();
  const cost = useProjectCost(projectId);
  if (cost.isPending) return <Skeleton className="h-28" />;
  if (cost.isError) return <p className="text-sm text-danger">{t("dashboard.error")}</p>;
  const { totals, budget_id } = cost.data;
  const over = totals.variance.trim().startsWith("-");
  return (
    <div className="space-y-3" data-widget="cost.summary">
      <dl className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label={t("cost.figure.budget")} value={<MoneyText value={totals.budget} />} />
        <Stat label={t("cost.figure.actual")} value={<MoneyText value={totals.actual} />} />
        <Stat label={t("cost.figure.forecast")} value={<MoneyText value={totals.forecast} />} />
        <Stat label={t("cost.figure.variance")} value={<MoneyText value={totals.variance} />} tone={over ? "warning" : undefined} />
      </dl>
      <p className="text-sm text-fg-muted">
        {!budget_id && `${t("widget.cost.summary.no_budget")} `}
        <Link to="/cost" className="text-brand hover:underline">
          {t("widget.cost.summary.open")}
        </Link>
      </p>
    </div>
  );
}
