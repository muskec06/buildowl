import { useQuery } from "@tanstack/react-query";
import { createColumnHelper } from "@tanstack/react-table";
import { Plus } from "lucide-react";
import { useMemo } from "react";
import { useNavigate } from "react-router";

import { api, call, type Schemas } from "@/api/client";
import { exportUrl } from "@/app/list/exportUrl";
import { useSavedViews } from "@/app/list/views";
import { useProject } from "@/app/project";
import { Button, DataTable, MoneyText, StatusBadge, PageTitle } from "@/design";
import { useI18n } from "@/i18n";

import type { DocStatus } from "./parts";

type Budget = Schemas["BudgetOut"];

/** Budgets (and revisions) of the current project, newest first. */
export function BudgetList() {
  const { t, locale } = useI18n();
  const navigate = useNavigate();
  const { current, can } = useProject();
  const saved = useSavedViews("cost.budgets");
  const list = useQuery({
    queryKey: ["cost", "budgets", current?.id],
    queryFn: () => call(api.GET("/api/v1/cost/budgets", { params: { query: { project_id: current?.id } } })),
  });
  const open = (list.data ?? []).some((b) => b.status === "draft" || b.status === "pending");

  const columns = useMemo(() => {
    const c = createColumnHelper<Budget>();
    return [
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
      c.accessor("revision_of", {
        header: t("budget.field.kind"),
        meta: { label: t("budget.field.kind") },
        cell: (v) => t(v.getValue() ? "budget.kind.revision" : "budget.kind.first"),
      }),
      c.accessor("total", {
        header: t("budget.field.total"),
        meta: { label: t("budget.field.total"), numeric: true },
        cell: (v) => <MoneyText value={v.getValue()} />,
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
        <PageTitle>{t("budget.list.title")}</PageTitle>
        {current && can("cost.budget.write") && !open && (
          <Button icon={<Plus className="size-4" aria-hidden />} onClick={() => navigate("/cost/budgets/new")}>
            {t("budget.new")}
          </Button>
        )}
      </div>
      <DataTable
        label={t("budget.list.title")}
        columns={columns}
        data={list.data ?? []}
        getRowId={(r) => r.id}
        state={saved.state}
        onStateChange={saved.setState}
        loading={list.isPending}
        error={list.isError ? t("list.error") : undefined}
        onRetry={() => void list.refetch()}
        onRowOpen={(r) => navigate(`/cost/budgets/${r.id}`)}
        exportHref={(view) => exportUrl("/api/v1/cost/export/budgets.xlsx", { project_id: current?.id }, view, locale)}
        empty={{ title: t("budget.list.empty") }}
      />
    </div>
  );
}
