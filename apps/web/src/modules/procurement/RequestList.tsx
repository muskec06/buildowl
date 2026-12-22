import { createColumnHelper } from "@tanstack/react-table";
import { Plus } from "lucide-react";
import { useMemo } from "react";
import { useNavigate } from "react-router";

import { api, call, type Schemas } from "@/api/client";
import { SavedViewPicker } from "@/app/list/SavedViewPicker";
import { exportUrl } from "@/app/list/exportUrl";
import { useCursorList, useSavedViews, useServerView } from "@/app/list/views";
import { useProject } from "@/app/project";
import { Button, DataTable, DateText, Select, StatusBadge, PageTitle } from "@/design";
import { useI18n } from "@/i18n";

import { DOC_STATUSES, type DocStatus } from "./parts";

type Request = Schemas["RequestOut"];
const ALL = "__all__";

/** Purchase requests of the current project. */
export function RequestList() {
  const { t, locale } = useI18n();
  const navigate = useNavigate();
  const { current, can } = useProject();
  const saved = useSavedViews("procurement.requests");
  const status = saved.state.params?.status as DocStatus | undefined;
  const query = { project_id: current?.id, status };
  const view = useServerView(saved.state);
  const list = useCursorList(["procurement", "requests", query], (cursor) =>
    call(api.GET("/api/v1/procurement/requests", { params: { query: { ...query, ...view, cursor, limit: 100 } } })),
    { view },
  );

  const columns = useMemo(() => {
    const c = createColumnHelper<Request>();
    return [
      c.accessor("request_date", {
        header: t("request.field.request_date"),
        meta: { label: t("request.field.request_date") },
        cell: (v) => <DateText value={v.getValue()} />,
      }),
      c.accessor("number_series", {
        header: t("contract.field.document_no"),
        meta: { label: t("contract.field.document_no"), nowrap: true },
        cell: (v) => v.getValue() ?? "—",
      }),
      c.accessor("description", {
        header: t("request.field.description"),
        meta: { label: t("request.field.description"), card: "title" },
        cell: (v) => v.getValue() ?? "—",
      }),
      c.accessor("line_count", {
        header: t("request.field.line_count"),
        meta: { label: t("request.field.line_count"), numeric: true },
      }),
      c.accessor("needed_by", {
        header: t("request.field.needed_by"),
        meta: { label: t("request.field.needed_by") },
        cell: (v) => (v.getValue() ? <DateText value={v.getValue()!} /> : "—"),
      }),
      c.accessor("status", {
        header: t("contract.field.status"),
        meta: { label: t("contract.field.status") },
        cell: (v) => <StatusBadge status={v.getValue() as DocStatus} />,
      }),
    ];
  }, [t]);

  return (
    <div className="space-y-4 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <PageTitle>{t("request.list.title")}</PageTitle>
        {current && can("procurement.request.write") && (
          <Button icon={<Plus className="size-4" aria-hidden />} onClick={() => navigate("/procurement/requests/new")}>
            {t("request.new")}
          </Button>
        )}
      </div>
      <DataTable
        label={t("request.list.title")}
        columns={columns}
        data={list.rows}
        getRowId={(r) => r.id}
        state={saved.state}
        onStateChange={saved.setState}
        loading={list.loading}
        error={list.error ? t("list.error") : undefined}
        onRetry={list.retry}
        remote
        refreshing={list.refreshing}
        hasMore={list.hasMore}
        loadingMore={list.loadingMore}
        onLoadMore={list.onLoadMore}
        onRowOpen={(r) => navigate(`/procurement/requests/${r.id}`)}
        exportHref={(view) => exportUrl("/api/v1/procurement/export/requests.xlsx", query, view, locale)}
        empty={{ title: t("request.list.empty") }}
        toolbar={
          <>
            <div className="w-44">
              <Select
                aria-label={t("contract.field.status")}
                value={status ?? ALL}
                onValueChange={(v) =>
                  saved.setState({ ...saved.state, params: v === ALL ? {} : { ...saved.state.params, status: v } })
                }
                options={[
                  { value: ALL, label: `${t("contract.field.status")}: ${t("list.all")}` },
                  ...DOC_STATUSES.map((s) => ({ value: s, label: t(`status.${s}`) })),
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
