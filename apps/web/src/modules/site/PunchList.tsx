import { createColumnHelper } from "@tanstack/react-table";
import { Plus } from "lucide-react";
import { useMemo } from "react";
import { useNavigate } from "react-router";

import { api, call } from "@/api/client";
import { SavedViewPicker } from "@/app/list/SavedViewPicker";
import { exportUrl } from "@/app/list/exportUrl";
import { useCursorList, useSavedViews } from "@/app/list/views";
import { useProject } from "@/app/project";
import { useParties } from "@/app/reference";
import { Badge, Button, Checkbox, DataTable, DateText, EmptyState, Select, PageTitle } from "@/design";
import { useI18n } from "@/i18n";

import { useLocations } from "./parts";
import { PUNCH_STATUSES, PUNCH_TONE, type Punch, type PunchStatus } from "./punch";

const ALL = "__all__";

/** Punch list of the current project: open items first, earliest due date first. */
export function PunchList() {
  const { t, locale } = useI18n();
  const navigate = useNavigate();
  const { current, can } = useProject();
  const parties = useParties();
  const locations = useLocations(current?.id);
  const saved = useSavedViews("site.punch");
  const params = saved.state.params ?? {};
  const query = {
    project_id: current?.id ?? "",
    status: (params.status as PunchStatus | undefined) || undefined,
    party_id: params.party_id || undefined,
    location_id: params.location_id || undefined,
    overdue: params.overdue === "1" || undefined,
  };
  const list = useCursorList(
    ["site", "punch", "pages", query],
    (cursor) => call(api.GET("/api/v1/site/punch", { params: { query: { ...query, cursor: Number(cursor ?? 0), limit: 100 } } })),
    { enabled: Boolean(current) },
  );
  const setParam = (name: string, value: string | undefined) => {
    const next = { ...params };
    if (value) next[name] = value;
    else delete next[name];
    saved.setState({ ...saved.state, params: next });
  };

  const columns = useMemo(() => {
    const c = createColumnHelper<Punch>();
    return [
      c.accessor("code", { header: t("punch.field.code"), meta: { label: t("punch.field.code") } }),
      c.accessor("title", { header: t("punch.field.title"), meta: { label: t("punch.field.title"), card: "title" } }),
      c.accessor("location_id", { header: t("site.field.location"), meta: { label: t("site.field.location") }, cell: (v) => locations.name(v.getValue()) ?? "—" }),
      c.accessor("party_name", { header: t("punch.field.party"), meta: { label: t("punch.field.party") }, cell: (v) => v.getValue() ?? "—" }),
      c.accessor("due_date", {
        header: t("punch.field.due_date"),
        meta: { label: t("punch.field.due_date") },
        cell: (v) => (
          <span className="inline-flex items-center gap-1">
            <DateText value={v.getValue() ?? null} />
            {v.row.original.overdue && <Badge tone="danger">{t("punch.overdue")}</Badge>}
          </span>
        ),
      }),
      c.accessor("status", { header: t("contract.field.status"), meta: { label: t("contract.field.status") }, cell: (v) => <Badge tone={PUNCH_TONE[v.getValue()]}>{t(`punch.status.${v.getValue() as PunchStatus}`)}</Badge> }),
      c.accessor("photo_count", { header: t("punch.field.photos"), meta: { label: t("punch.field.photos"), numeric: true } }),
    ];
  }, [t, locations]);

  if (!current) return <EmptyState title={t("site.no_project")} />;
  return (
    <div className="space-y-4 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <PageTitle>{t("punch.list.title")}</PageTitle>
        {can("site.punch.write") && (
          <Button icon={<Plus className="size-4" aria-hidden />} onClick={() => navigate("/site/punch/new")}>
            {t("punch.new")}
          </Button>
        )}
      </div>
      <DataTable
        label={t("punch.list.title")}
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
        onRowOpen={(r) => navigate(`/site/punch/${r.id}`)}
        exportHref={(view) => exportUrl("/api/v1/site/export/punch.xlsx", query, view, locale)}
        empty={{ title: t("punch.list.empty") }}
        toolbar={
          <>
            <div className="w-40">
              <Select
                aria-label={t("contract.field.status")}
                value={query.status ?? ALL}
                onValueChange={(v) => setParam("status", v === ALL ? undefined : v)}
                options={[{ value: ALL, label: `${t("contract.field.status")}: ${t("list.all")}` }, ...PUNCH_STATUSES.map((s) => ({ value: s, label: t(`punch.status.${s}`) }))]}
              />
            </div>
            <div className="w-48">
              <Select
                aria-label={t("punch.field.party")}
                value={query.party_id ?? ALL}
                onValueChange={(v) => setParam("party_id", v === ALL ? undefined : v)}
                options={[{ value: ALL, label: `${t("punch.field.party")}: ${t("list.all")}` }, ...parties.parties.map((p) => ({ value: p.id, label: p.name }))]}
              />
            </div>
            <div className="w-48">
              <Select
                aria-label={t("site.field.location")}
                value={query.location_id ?? ALL}
                onValueChange={(v) => setParam("location_id", v === ALL ? undefined : v)}
                options={[{ value: ALL, label: `${t("site.field.location")}: ${t("list.all")}` }, ...locations.rows.map((l) => ({ value: l.id, label: `${l.code} ${l.name}` }))]}
              />
            </div>
            <Checkbox label={t("punch.filter.overdue")} checked={query.overdue === true} onChange={(e) => setParam("overdue", e.target.checked ? "1" : undefined)} />
            <SavedViewPicker saved={saved} />
          </>
        }
      />
    </div>
  );
}
