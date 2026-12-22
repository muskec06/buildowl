import { createColumnHelper } from "@tanstack/react-table";
import { Plus } from "lucide-react";
import { useMemo } from "react";
import { useNavigate } from "react-router";

import { api, call, type Schemas } from "@/api/client";
import { SavedViewPicker } from "@/app/list/SavedViewPicker";
import { exportUrl } from "@/app/list/exportUrl";
import { useCursorList, useSavedViews, useServerView } from "@/app/list/views";
import { useProject } from "@/app/project";
import { useCostCodes, useParties } from "@/app/reference";
import { Button, DataTable, DateText, MoneyText, Select, StatusBadge, PageTitle } from "@/design";
import { useI18n } from "@/i18n";

import { DOC_STATUSES, type DocStatus } from "./parts";

type Expense = Schemas["ExpenseOut"];
const ALL = "__all__";

/** Expenses without contract or order of the current project. */
export function ExpenseList() {
  const { t, locale } = useI18n();
  const navigate = useNavigate();
  const { current, can } = useProject();
  const costCodes = useCostCodes();
  const parties = useParties();
  const saved = useSavedViews("cost.expenses");
  const status = saved.state.params?.status as DocStatus | undefined;
  const query = { project_id: current?.id, status };
  const view = useServerView(saved.state);
  const list = useCursorList(["cost", "expenses", query], (cursor) =>
    call(api.GET("/api/v1/cost/expenses", { params: { query: { ...query, ...view, cursor, limit: 100 } } })),
    { view },
  );

  const columns = useMemo(() => {
    const c = createColumnHelper<Expense>();
    return [
      c.accessor("expense_date", {
        header: t("expense.field.expense_date"),
        meta: { label: t("expense.field.expense_date") },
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
      }),
      c.accessor("cost_code_id", {
        header: t("request.line.cost_code"),
        meta: { label: t("request.line.cost_code") },
        cell: (v) => costCodes.name(v.getValue()) ?? "—",
      }),
      c.accessor("party_id", {
        header: t("quote.field.party"),
        meta: { label: t("quote.field.party") },
        cell: (v) => parties.name(v.getValue()) ?? "—",
      }),
      c.accessor("gross", {
        header: t("expense.field.gross"),
        meta: { label: t("expense.field.gross"), numeric: true },
        cell: (v) => <MoneyText value={v.getValue()} />,
      }),
      c.accessor("status", {
        header: t("contract.field.status"),
        meta: { label: t("contract.field.status") },
        cell: (v) => <StatusBadge status={v.getValue() as DocStatus} />,
      }),
    ];
  }, [t, costCodes, parties]);

  return (
    <div className="space-y-4 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <PageTitle>{t("expense.list.title")}</PageTitle>
        {current && can("cost.expense.write") && (
          <Button icon={<Plus className="size-4" aria-hidden />} onClick={() => navigate("/cost/expenses/new")}>
            {t("expense.new")}
          </Button>
        )}
      </div>
      <DataTable
        label={t("expense.list.title")}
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
        onRowOpen={(r) => navigate(`/cost/expenses/${r.id}`)}
        exportHref={(view) => exportUrl("/api/v1/cost/export/expenses.xlsx", query, view, locale)}
        empty={{ title: t("expense.list.empty") }}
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
