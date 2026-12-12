import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";

import { api, call, type Schemas } from "@/api/client";
import { Badge, Chart, Skeleton, Stat, formatDate, formatDecimal, formatPercent, shiftDecimal, type ChartSeries } from "@/design";
import { useI18n } from "@/i18n";

export type Curve = Schemas["CurveOut"];
export type CurveBasis = Curve["basis"];

export function useCurve(projectId: string | undefined, basis: CurveBasis) {
  return useQuery({
    queryKey: ["schedule", "curve", projectId, basis],
    queryFn: () => call(api.GET("/api/v1/schedule/curve", { params: { query: { project_id: projectId!, basis } } })),
    enabled: Boolean(projectId),
  });
}

/** API percent "38.50" → ratio "0.385" for the percent formatters. */
export const ratio = (pct: string) => shiftDecimal(pct, -2);

/** Planned / actual / baseline S curve with today's figures and the delay warning. */
export function CurveView({ curve, height }: { curve: Curve; height?: number }) {
  const { t, locale } = useI18n();
  const series = useMemo(() => {
    const out: ChartSeries[] = [
      { key: "planned", label: t("schedule.curve.planned"), values: curve.points.map((p) => p.planned) },
      { key: "actual", label: t("schedule.curve.actual"), values: curve.points.map((p) => p.actual) },
    ];
    if (curve.points.some((p) => p.baseline !== null)) {
      out.push({ key: "baseline", label: t("schedule.baseline"), values: curve.points.map((p) => p.baseline), reference: true });
    }
    return out;
  }, [curve, t]);
  const categories = useMemo(() => curve.points.map((p) => formatDate(p.date, locale)), [curve, locale]);
  const signed = (v: string) => `${v.startsWith("-") ? "−" : "+"}${formatDecimal(v.replace(/^-/, ""), locale)}`;
  const pct = (v: string | null | undefined) => (v == null ? "—" : formatPercent(ratio(v), locale));
  if (curve.points.length === 0) return <p className="text-sm text-fg-muted">{t("schedule.curve.empty")}</p>;
  return (
    <div className="space-y-3">
      <dl className="grid grid-cols-3 gap-3">
        <Stat label={t("schedule.curve.planned_now")} value={pct(curve.planned_now)} />
        <Stat label={t("schedule.curve.actual_now")} value={pct(curve.actual_now)} />
        <Stat
          label={t("schedule.curve.variance")}
          value={curve.variance == null ? "—" : t("schedule.curve.points", { value: signed(curve.variance) })}
          tone={curve.behind ? "warning" : undefined}
        />
      </dl>
      {curve.behind && (
        <p role="status" className="flex items-center gap-2 text-sm text-fg">
          <Badge tone="warning">{t("schedule.curve.behind")}</Badge>
          {t("schedule.curve.behind_body", { threshold: curve.threshold })}
        </p>
      )}
      <Chart
        kind="line"
        max={100}
        label={t("schedule.curve.title")}
        categoryLabel={t("schedule.curve.period")}
        categories={categories}
        series={series}
        format={(v) => formatPercent(ratio(v), locale)}
        height={height}
      />
    </div>
  );
}

/** The curve with its loading and error states. */
export function CurveBlock({ projectId, basis, height }: { projectId: string; basis: CurveBasis; height?: number }) {
  const { t } = useI18n();
  const curve = useCurve(projectId, basis);
  if (curve.isPending) return <Skeleton className="h-64" />;
  if (curve.isError) return <p className="text-sm text-danger">{t("dashboard.error")}</p>;
  return <CurveView curve={curve.data} height={height} />;
}
