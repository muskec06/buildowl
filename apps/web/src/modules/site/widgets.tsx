import { Link } from "react-router";

import type { WidgetProps } from "@/app/dashboard/types";
import { DateText, PercentText, Skeleton, Stat } from "@/design";
import { useI18n } from "@/i18n";

import { percentRatio, useProgress } from "./progress";

/** Physical progress tile: Σ (weight × completion) of the approved progress entries. */
export function SiteProgress({ projectId }: WidgetProps) {
  const { t } = useI18n();
  const progress = useProgress(projectId);
  if (progress.isPending) return <Skeleton className="h-28" />;
  if (progress.isError) return <p className="text-sm text-danger">{t("dashboard.error")}</p>;
  const { physical_percent, reported_at, items } = progress.data;
  const started = items.filter((i) => i.report_id).length;
  return (
    <div className="space-y-3" data-widget="site.progress">
      <dl className="grid grid-cols-2 gap-3">
        <Stat label={t("progress.physical")} value={<PercentText value={percentRatio(physical_percent)} />} meter={percentRatio(physical_percent)} />
        <Stat label={t("progress.reported_at")} value={<DateText value={reported_at ?? null} />} />
      </dl>
      <p className="text-sm text-fg-muted">
        {t("widget.site.progress.items", { started: String(started), total: String(items.length) })}{" "}
        <Link to="/site/progress" className="text-brand hover:underline">
          {t("widget.site.progress.open")}
        </Link>
      </p>
    </div>
  );
}
