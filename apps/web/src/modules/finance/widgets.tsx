import { useQuery } from "@tanstack/react-query";
import { FileSpreadsheet } from "lucide-react";
import { useMemo } from "react";

import { api, call } from "@/api/client";
import type { WidgetProps } from "@/app/dashboard/types";
import { Chart, DownloadLink, MoneyText, Skeleton, Stat, formatMoney, formatMonth, StatGrid, Table, Td, Th, Tr } from "@/design";
import { useI18n, type MessageKey } from "@/i18n";

/** Cash flow tile: payments made (paid) and scheduled cheques per month, plus open debt. */
export function CashFlow({ projectId }: WidgetProps) {
  const { t, locale } = useI18n();
  const flow = useQuery({
    queryKey: ["finance", "cash-flow", projectId],
    queryFn: () => call(api.GET("/api/v1/finance/cash-flow", { params: { query: { project_id: projectId } } })),
  });
  const months = flow.data?.months;
  const categories = useMemo(() => (months ?? []).map((m) => formatMonth(m.month, locale)), [months, locale]);
  const series = useMemo(
    () => [
      { key: "paid", label: t("finance.cashflow.paid"), values: (months ?? []).map((m) => m.paid) },
      { key: "scheduled", label: t("finance.cashflow.scheduled"), values: (months ?? []).map((m) => m.scheduled) },
    ],
    [months, t],
  );
  if (flow.isPending) return <Skeleton className="h-64" />;
  if (flow.isError) return <p className="text-sm text-danger">{t("dashboard.error")}</p>;
  const data = flow.data;
  const report = `/api/v1/finance/cash-flow.xlsx?${new URLSearchParams({ project_id: projectId })}`;
  return (
    <div className="space-y-3" data-widget="finance.cashflow">
      <StatGrid>
        <Stat label={t("finance.cashflow.paid")} value={<MoneyText value={data.paid} />} />
        <Stat label={t("finance.cashflow.scheduled")} value={<MoneyText value={data.scheduled} />} />
        <Stat label={t("finance.cashflow.total")} value={<MoneyText value={data.total} />} />
        <Stat label={t("finance.cashflow.open_debt")} value={<MoneyText value={data.open_debt} />} />
      </StatGrid>
      {categories.length === 0 ? (
        <p className="text-sm text-fg-muted">{t("dashboard.no_data")}</p>
      ) : (
        <Chart
          label={t("widget.finance.cashflow")}
          categoryLabel={t("finance.cashflow.month")}
          categories={categories}
          series={series}
          format={(v) => formatMoney(v, locale, "₺")}
        />
      )}
      {data.sources.length > 0 && (
        <Table aria-label={t("finance.cashflow.source")}>
          <thead>
            <tr>
              <Th>{t("finance.cashflow.source")}</Th>
              <Th numeric>{t("finance.cashflow.paid")}</Th>
              <Th numeric>{t("finance.cashflow.scheduled")}</Th>
              <Th numeric>{t("finance.cashflow.total")}</Th>
            </tr>
          </thead>
          <tbody>
            {data.sources.map((s) => (
              <Tr key={s.source}>
                <Td>{t(`finance.cashflow.source.${s.source}` as MessageKey)}</Td>
                <Td numeric>
                  <MoneyText value={s.paid} />
                </Td>
                <Td numeric>
                  <MoneyText value={s.scheduled} />
                </Td>
                <Td numeric>
                  <MoneyText value={s.total} />
                </Td>
              </Tr>
            ))}
          </tbody>
        </Table>
      )}
      <div className="flex justify-end">
        <DownloadLink href={report} size="sm" icon={<FileSpreadsheet className="size-4" aria-hidden />}>
          {t("finance.cashflow.report")}
        </DownloadLink>
      </div>
    </div>
  );
}
