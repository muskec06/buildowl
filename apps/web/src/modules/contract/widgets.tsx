import { useQuery } from "@tanstack/react-query";
import { useCallback, useMemo } from "react";
import { FileSpreadsheet } from "lucide-react";
import { Link } from "react-router";

import { api, call } from "@/api/client";
import type { WidgetProps } from "@/app/dashboard/types";
import {
  Badge,
  Chart,
  DownloadLink,
  MoneyText,
  PercentText,
  Skeleton,
  Stat,
  formatMonth,
  formatMoney,
} from "@/design";
import { useI18n } from "@/i18n";

import { warningKey } from "./claimParts";

/** Shared by the totals and unit tiles: one request (group_by=unit). */
function useSummary({ projectId, basis, today }: WidgetProps) {
  return useQuery({
    queryKey: ["contract", "summary", projectId, basis, today],
    queryFn: () =>
      call(
        api.GET("/api/v1/contract/summary", {
          params: {
            query: { project_id: projectId, basis, today, group_by: "unit" },
          },
        }),
      ),
  });
}

function Failed() {
  const { t } = useI18n();
  return <p className="text-sm text-danger">{t("dashboard.error")}</p>;
}

function useMoneyFormat() {
  const { locale } = useI18n();
  return useCallback((v: string) => formatMoney(v, locale, "₺"), [locale]);
}

export function Totals(props: WidgetProps) {
  const { t } = useI18n();
  const summary = useSummary(props);
  if (summary.isPending) return <Skeleton className="h-28" />;
  if (summary.isError) return <Failed />;
  const totals = summary.data.totals;
  const money = [
    "current_amount",
    "total_gross",
    "remaining",
    "total_payable",
    "claim_payments",
    "remaining_debt",
  ] as const;
  const report = `/api/v1/contract/report.xlsx?${new URLSearchParams({
    project_id: props.projectId,
    basis: props.basis,
    today: props.today,
  })}`;
  return (
    <div className="space-y-3">
      <dl
        className="grid grid-cols-2 gap-3 md:grid-cols-3"
        data-widget="contract.totals"
      >
        <Stat
          label={t("contract.summary.completion")}
          value={<PercentText value={totals.completion} />}
          meter={totals.completion}
        />
        <Stat label={t("widget.contract.contracts")} value={totals.contracts} />
        <Stat
          label={t("widget.contract.overdue")}
          value={totals.overdue}
          tone={totals.overdue > 0 ? "warning" : undefined}
        />
        {money.map((k) => (
          <Stat
            key={k}
            label={t(`contract.summary.${k}`)}
            value={<MoneyText value={totals[k]} />}
          />
        ))}
      </dl>
      <div className="flex justify-end">
        <DownloadLink
          href={report}
          size="sm"
          icon={<FileSpreadsheet className="size-4" aria-hidden />}
        >
          {t("widget.contract.report")}
        </DownloadLink>
      </div>
    </div>
  );
}

export function Monthly({ projectId, basis }: WidgetProps) {
  const { t, locale } = useI18n();
  const format = useMoneyFormat();
  const monthly = useQuery({
    queryKey: ["contract", "summary", "monthly", projectId, basis],
    queryFn: () =>
      call(
        api.GET("/api/v1/contract/summary/monthly", {
          params: { query: { project_id: projectId, basis } },
        }),
      ),
  });
  const months = monthly.data?.months;
  const categories = useMemo(
    () => (months ?? []).map((m) => formatMonth(m.month, locale)),
    [months, locale],
  );
  const series = useMemo(
    () => [
      {
        key: "gross",
        label: t("claim.field.gross"),
        values: (months ?? []).map((m) => m.gross),
      },
      {
        key: "payable",
        label: t("claim.field.payable"),
        values: (months ?? []).map((m) => m.payable),
      },
    ],
    [months, t],
  );
  if (monthly.isPending) return <Skeleton className="h-64" />;
  if (monthly.isError) return <Failed />;
  if (categories.length === 0)
    return <p className="text-sm text-fg-muted">{t("dashboard.no_data")}</p>;
  return (
    <Chart
      label={t("widget.contract.monthly")}
      categoryLabel={t("widget.contract.month")}
      categories={categories}
      series={series}
      format={format}
    />
  );
}

export function ByUnit(props: WidgetProps) {
  const { t } = useI18n();
  const format = useMoneyFormat();
  const summary = useSummary(props);
  const groups = summary.data?.groups;
  const categories = useMemo(
    () => (groups ?? []).map((g) => g.label || t("widget.contract.no_unit")),
    [groups, t],
  );
  const series = useMemo(
    () => [
      {
        key: "current_amount",
        label: t("contract.summary.current_amount"),
        values: (groups ?? []).map((g) => g.current_amount),
      },
      {
        key: "total_gross",
        label: t("contract.summary.total_gross"),
        values: (groups ?? []).map((g) => g.total_gross),
      },
    ],
    [groups, t],
  );
  if (summary.isPending) return <Skeleton className="h-64" />;
  if (summary.isError) return <Failed />;
  if (categories.length === 0)
    return <p className="text-sm text-fg-muted">{t("dashboard.no_data")}</p>;
  return (
    <Chart
      label={t("widget.contract.by_unit")}
      categoryLabel={t("contract.field.unit")}
      categories={categories}
      series={series}
      format={format}
      horizontal
      height={Math.max(160, categories.length * 44)}
    />
  );
}

export function Warnings({ projectId, basis, today }: WidgetProps) {
  const { t, tx } = useI18n();
  const warnings = useQuery({
    queryKey: ["contract", "warnings", projectId, basis, today],
    queryFn: () =>
      call(
        api.GET("/api/v1/contract/warnings", {
          params: { query: { project_id: projectId, basis, today } },
        }),
      ),
  });
  if (warnings.isPending) return <Skeleton className="h-24" />;
  if (warnings.isError) return <Failed />;
  const rows = warnings.data.contracts;
  if (rows.length === 0)
    return (
      <p className="text-sm text-fg-muted">
        {t("widget.contract.warnings.none")}
      </p>
    );
  return (
    <ul
      className="divide-y divide-border"
      aria-label={t("widget.contract.warnings")}
    >
      {rows.map((c) => (
        <li
          key={c.contract_id}
          className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2"
        >
          <Link
            to={`/contract/${c.contract_id}`}
            className="font-medium text-brand hover:underline"
          >
            {c.number}
          </Link>
          <span className="text-sm text-fg-muted">{c.party}</span>
          <span className="flex flex-wrap gap-1.5">
            {c.codes.map((code) => (
              <Badge key={code} tone="warning">
                {tx(warningKey(code))}
              </Badge>
            ))}
          </span>
        </li>
      ))}
    </ul>
  );
}
