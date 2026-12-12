import { Link } from "react-router";

import { useProject } from "@/app/project";
import { Card, DateText, EmptyState, PercentText, Skeleton, Stat, Table, Td, Th, Tr, formatDecimal } from "@/design";
import { useI18n } from "@/i18n";

import { percentRatio, useProgress } from "./progress";

/** /site/progress — each leaf work item's approved state and the project's physical progress. */
export function ProgressSummary() {
  const { t, locale } = useI18n();
  const { current } = useProject();
  const progress = useProgress(current?.id);
  const header = <h1 className="text-xl font-semibold text-fg">{t("progress.summary.title")}</h1>;

  if (!current) {
    return (
      <div className="space-y-4 p-4 sm:p-6">
        {header}
        <EmptyState title={t("shell.project.none")} />
      </div>
    );
  }
  if (progress.isError) {
    return (
      <div className="space-y-4 p-4 sm:p-6">
        {header}
        <EmptyState title={t("list.error")} />
      </div>
    );
  }
  if (!progress.data) {
    return (
      <div className="space-y-4 p-4 sm:p-6" aria-busy>
        {header}
        <Skeleton className="h-24 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }
  const { physical_percent, reported_at, items } = progress.data;
  const qty = (value: string | null, unit: string | null) => (value === null ? "—" : `${formatDecimal(value, locale, 3)}${unit ? ` ${unit}` : ""}`);
  return (
    <div className="space-y-4 p-4 sm:p-6">
      {header}
      <dl className="grid grid-cols-2 gap-3 sm:max-w-xl">
        <Stat label={t("progress.physical")} value={<PercentText value={percentRatio(physical_percent)} />} meter={percentRatio(physical_percent)} />
        <Stat label={t("progress.reported_at")} value={<DateText value={reported_at ?? null} />} />
      </dl>
      <Card title={t("progress.items")}>
        {items.length === 0 ? (
          <p className="text-sm text-fg-muted">{t("progress.no_items")}</p>
        ) : (
          <Table aria-label={t("progress.items")}>
            <thead>
              <Tr>
                <Th>{t("progress.field.item")}</Th>
                <Th numeric>{t("progress.field.planned")}</Th>
                <Th numeric>{t("progress.field.weight")}</Th>
                <Th numeric>{t("progress.field.done")}</Th>
                <Th numeric>{t("progress.completion")}</Th>
                <Th>{t("progress.field.report")}</Th>
              </Tr>
            </thead>
            <tbody>
              {items.map((i) => (
                <Tr key={i.work_item_id}>
                  <Td>
                    <span className="font-medium">{i.code}</span> {i.name}
                  </Td>
                  <Td numeric>{qty(i.planned_quantity ?? null, i.unit)}</Td>
                  <Td numeric>{i.weight ? formatDecimal(i.weight, locale, 4) : "—"}</Td>
                  <Td numeric>{qty(i.quantity ?? null, i.unit)}</Td>
                  <Td numeric>
                    <PercentText value={percentRatio(i.completion)} />
                  </Td>
                  <Td>
                    {i.report_id ? (
                      <Link to={`/site/reports/${i.report_id}`} className="text-brand hover:underline">
                        <DateText value={i.report_date ?? null} />
                      </Link>
                    ) : (
                      "—"
                    )}
                  </Td>
                </Tr>
              ))}
            </tbody>
          </Table>
        )}
      </Card>
    </div>
  );
}
