import { createColumnHelper } from "@tanstack/react-table";
import { Plus } from "lucide-react";
import { useMemo } from "react";
import { useNavigate } from "react-router";

import { api, call, type Schemas } from "@/api/client";
import { SavedViewPicker } from "@/app/list/SavedViewPicker";
import { exportUrl } from "@/app/list/exportUrl";
import { useCursorList, useSavedViews, useServerView } from "@/app/list/views";
import { useProject } from "@/app/project";
import { useParties } from "@/app/reference";
import { Button, Checkbox, DataTable, DateInput, DateText, MoneyText, Select, PageTitle } from "@/design";
import { useI18n } from "@/i18n";

import { CHEQUE_STATUSES, ChequeStatusBadge, type ChequeStatus } from "./parts";

type Cheque = Schemas["ChequeOut"];
type Direction = Cheque["direction"];
const ALL = "__all__";

/** Cheques of the current project: direction, status, due window and overdue filters. */
export function ChequeList() {
  const { t, locale } = useI18n();
  const navigate = useNavigate();
  const { current, can } = useProject();
  const parties = useParties();
  const saved = useSavedViews("finance.cheques");
  const params = saved.state.params ?? {};
  const setParam = (name: string, value: string | undefined) => {
    const next = { ...params };
    if (value) next[name] = value;
    else delete next[name];
    saved.setState({ ...saved.state, params: next });
  };
  const query = {
    project_id: current?.id,
    direction: params.direction as Direction | undefined,
    status: params.status as ChequeStatus | undefined,
    due_from: params.due_from,
    due_to: params.due_to,
    overdue: params.overdue === "1" ? true : undefined,
  };
  const view = useServerView(saved.state);
  const list = useCursorList(["finance", "cheques", query], (cursor) =>
    call(api.GET("/api/v1/finance/cheques", { params: { query: { ...query, ...view, cursor, limit: 100 } } })),
    { view },
  );

  const columns = useMemo(() => {
    const c = createColumnHelper<Cheque>();
    return [
      c.accessor("due_date", {
        header: t("cheque.field.due_date"),
        meta: { label: t("cheque.field.due_date") },
        cell: (v) => <DateText value={v.getValue()} />,
      }),
      c.accessor((r) => t(`cheque.direction.${r.direction}`), {
        id: "direction",
        header: t("cheque.field.direction"),
        meta: { label: t("cheque.field.direction") },
      }),
      c.accessor("cheque_no", { header: t("cheque.field.cheque_no"), meta: { label: t("cheque.field.cheque_no") } }),
      c.accessor("bank", { header: t("cheque.field.bank"), meta: { label: t("cheque.field.bank") } }),
      c.accessor((r) => parties.name(r.party_id) ?? "", {
        id: "party",
        header: t("cheque.field.party"),
        meta: { label: t("cheque.field.party"), card: "title" },
      }),
      c.accessor("amount", {
        header: t("cheque.field.amount"),
        meta: { label: t("cheque.field.amount"), numeric: true, decimal: true },
        cell: (v) => <MoneyText value={v.getValue()} />,
      }),
      c.accessor("status", {
        header: t("cheque.field.status"),
        meta: { label: t("cheque.field.status") },
        cell: (v) => <ChequeStatusBadge status={v.getValue()} overdue={v.row.original.overdue} />,
      }),
    ];
  }, [t, parties]);

  return (
    <div className="space-y-4 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <PageTitle>{t("cheque.list.title")}</PageTitle>
        {current && can("finance.cheque.write") && (
          <Button icon={<Plus className="size-4" aria-hidden />} onClick={() => navigate("/finance/cheques/new")}>
            {t("cheque.new")}
          </Button>
        )}
      </div>
      <DataTable
        label={t("cheque.list.title")}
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
        onRowOpen={(r) => navigate(`/finance/cheques/${r.id}`)}
        exportHref={(view) => exportUrl("/api/v1/finance/export/cheques.xlsx", query, view, locale)}
        empty={{ title: t("cheque.list.empty") }}
        toolbar={
          <>
            <div className="w-36">
              <Select
                aria-label={t("cheque.field.direction")}
                value={params.direction ?? ALL}
                onValueChange={(v) => setParam("direction", v === ALL ? undefined : v)}
                options={[
                  { value: ALL, label: `${t("cheque.field.direction")}: ${t("list.all")}` },
                  ...(["issued", "received"] as const).map((d) => ({ value: d, label: t(`cheque.direction.${d}`) })),
                ]}
              />
            </div>
            <div className="w-44">
              <Select
                aria-label={t("cheque.field.status")}
                value={params.status ?? ALL}
                onValueChange={(v) => setParam("status", v === ALL ? undefined : v)}
                options={[
                  { value: ALL, label: `${t("cheque.field.status")}: ${t("list.all")}` },
                  ...CHEQUE_STATUSES.map((s) => ({ value: s, label: t(`cheque.status.${s}`) })),
                ]}
              />
            </div>
            <div className="w-36">
              <DateInput
                aria-label={t("cheque.filter.due_from")}
                placeholder={t("cheque.filter.due_from")}
                value={params.due_from ?? ""}
                onValueChange={(v, ok) => ok && setParam("due_from", v || undefined)}
              />
            </div>
            <div className="w-36">
              <DateInput
                aria-label={t("cheque.filter.due_to")}
                placeholder={t("cheque.filter.due_to")}
                value={params.due_to ?? ""}
                onValueChange={(v, ok) => ok && setParam("due_to", v || undefined)}
              />
            </div>
            <Checkbox
              label={t("cheque.filter.overdue")}
              checked={params.overdue === "1"}
              onChange={(e) => setParam("overdue", e.target.checked ? "1" : undefined)}
            />
            <SavedViewPicker saved={saved} />
          </>
        }
      />
    </div>
  );
}
