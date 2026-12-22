import { createColumnHelper } from "@tanstack/react-table";
import { Plus } from "lucide-react";
import { useMemo } from "react";
import { useNavigate } from "react-router";

import { api, call } from "@/api/client";
import { SavedViewPicker } from "@/app/list/SavedViewPicker";
import { exportUrl } from "@/app/list/exportUrl";
import { useCursorList, useSavedViews } from "@/app/list/views";
import { useProject } from "@/app/project";
import { Button, DataTable, DateText, EmptyState, Select, StatusBadge, PageTitle } from "@/design";
import { useI18n } from "@/i18n";

import { REPORT_STATUSES, type Report } from "./reports";

const ALL = "__all__";
type Status = (typeof REPORT_STATUSES)[number];

/** Daily reports of the current project, newest day first. */
export function ReportList() {
  const { t, tx, locale } = useI18n();
  const navigate = useNavigate();
  const { current, can } = useProject();
  const saved = useSavedViews("site.reports");
  const status = saved.state.params?.status as Status | undefined;
  const list = useCursorList(
    ["site", "reports", "pages", current?.id, status],
    (cursor) => call(api.GET("/api/v1/site/reports", { params: { query: { project_id: current!.id, status, cursor: Number(cursor ?? 0), limit: 100 } } })),
    { enabled: Boolean(current) },
  );

  const columns = useMemo(() => {
    const c = createColumnHelper<Report>();
    return [
      c.accessor("report_date", { header: t("report.field.date"), meta: { label: t("report.field.date") }, cell: (v) => <DateText value={v.getValue()} /> }),
      c.accessor("number_series", { header: t("contract.field.document_no"), meta: { label: t("contract.field.document_no"), nowrap: true }, cell: (v) => v.getValue() ?? "—" }),
      c.accessor("weather", { header: t("report.field.weather"), meta: { label: t("report.field.weather") }, cell: (v) => (v.getValue() ? tx(`report.weather.${v.getValue()}`) : "—") }),
      c.accessor("headcount", { header: t("report.field.headcount"), meta: { label: t("report.field.headcount"), numeric: true } }),
      c.accessor("equipment_count", { header: t("report.field.equipment_count"), meta: { label: t("report.field.equipment_count"), numeric: true } }),
      c.accessor("status", { header: t("contract.field.status"), meta: { label: t("contract.field.status") }, cell: (v) => <StatusBadge status={v.getValue() as Status} /> }),
    ];
  }, [t, tx]);

  if (!current) return <EmptyState title={t("site.no_project")} />;
  return (
    <div className="space-y-4 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <PageTitle>{t("report.list.title")}</PageTitle>
        {can("site.daily_report.write") && (
          <Button icon={<Plus className="size-4" aria-hidden />} onClick={() => navigate("/site/reports/new")}>
            {t("report.new")}
          </Button>
        )}
      </div>
      <DataTable
        label={t("report.list.title")}
        columns={columns}
        data={list.rows}
        getRowId={(r) => r.id}
        state={saved.state}
        onStateChange={saved.setState}
        loading={list.loading}
        error={list.error ? t("list.error") : undefined}
        onRetry={list.retry}
        hasMore={list.hasMore}
        loadingMore={list.loadingMore}
        onLoadMore={list.onLoadMore}
        onRowOpen={(r) => navigate(`/site/reports/${r.id}`)}
        exportHref={(view) => exportUrl("/api/v1/site/export/reports.xlsx", { project_id: current?.id, status }, view, locale)}
        empty={{ title: t("report.list.empty") }}
        toolbar={
          <>
            <div className="w-44">
              <Select
                aria-label={t("contract.field.status")}
                value={status ?? ALL}
                onValueChange={(v) => saved.setState({ ...saved.state, params: v === ALL ? {} : { ...saved.state.params, status: v } })}
                options={[
                  { value: ALL, label: `${t("contract.field.status")}: ${t("list.all")}` },
                  ...REPORT_STATUSES.map((s) => ({ value: s, label: t(`status.${s}`) })),
                ]}
              />
            </div>
            <SavedViewPicker saved={saved} />
          </>
        }
      />
    </div>
  );
}
