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
import { Button, DataTable, DateInput, DateText, MoneyText, Select, StatusBadge, PageTitle } from "@/design";
import { useI18n } from "@/i18n";

type Payment = Schemas["PaymentOut"];
type Status = "draft" | "pending" | "approved" | "cancelled";
const ALL = "__all__";

/** Payments of the current project: date and status filters, saved views. */
export function PaymentList() {
  const { t, locale } = useI18n();
  const navigate = useNavigate();
  const { current, can } = useProject();
  const parties = useParties();
  const saved = useSavedViews("finance.payments");
  const params = saved.state.params ?? {};
  const setParam = (name: string, value: string | undefined) => {
    const next = { ...params };
    if (value) next[name] = value;
    else delete next[name];
    saved.setState({ ...saved.state, params: next });
  };
  const query = {
    project_id: current?.id,
    date_from: params.date_from,
    date_to: params.date_to,
    status: params.status as Status | undefined,
  };
  const view = useServerView(saved.state);
  const list = useCursorList(["finance", "payments", query], (cursor) =>
    call(api.GET("/api/v1/finance/payments", { params: { query: { ...query, ...view, cursor, limit: 100 } } })),
    { view },
  );

  const columns = useMemo(() => {
    const c = createColumnHelper<Payment>();
    const money = (key: "amount" | "allocated" | "unallocated") =>
      c.accessor(key, {
        header: t(`payment.field.${key}`),
        meta: { label: t(`payment.field.${key}`), numeric: true, decimal: true },
        cell: (v) => <MoneyText value={v.getValue()} />,
      });
    return [
      c.accessor("payment_date", {
        header: t("payment.field.payment_date"),
        meta: { label: t("payment.field.payment_date") },
        cell: (v) => <DateText value={v.getValue()} />,
      }),
      c.accessor((r) => parties.name(r.party_id) ?? "", {
        id: "party",
        header: t("payment.field.party"),
        meta: { label: t("payment.field.party"), card: "title" },
      }),
      c.accessor((r) => t(`payment.method.${r.method}`), {
        id: "method",
        header: t("payment.field.method"),
        meta: { label: t("payment.field.method") },
      }),
      c.accessor("reference", {
        header: t("payment.field.reference"),
        meta: { label: t("payment.field.reference") },
        cell: (v) => v.getValue() ?? "—",
      }),
      c.accessor("number_series", {
        header: t("contract.field.document_no"),
        meta: { label: t("contract.field.document_no"), nowrap: true },
        cell: (v) => v.getValue() ?? "—",
      }),
      money("amount"),
      money("unallocated"),
      c.accessor("status", {
        header: t("contract.field.status"),
        meta: { label: t("contract.field.status") },
        cell: (v) => <StatusBadge status={v.getValue() as Status} />,
      }),
    ];
  }, [t, parties]);

  return (
    <div className="space-y-4 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <PageTitle>{t("payment.list.title")}</PageTitle>
        {current && can("finance.payment.write") && (
          <Button icon={<Plus className="size-4" aria-hidden />} onClick={() => navigate("/finance/payments/new")}>
            {t("payment.new")}
          </Button>
        )}
      </div>
      <DataTable
        label={t("payment.list.title")}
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
        onRowOpen={(r) => navigate(`/finance/payments/${r.id}`)}
        exportHref={(view) => exportUrl("/api/v1/finance/export/payments.xlsx", query, view, locale)}
        empty={{ title: t("payment.list.empty") }}
        toolbar={
          <>
            <div className="w-36">
              <DateInput
                aria-label={t("claim.filter.from")}
                placeholder={t("claim.filter.from")}
                value={params.date_from ?? ""}
                onValueChange={(v, ok) => ok && setParam("date_from", v || undefined)}
              />
            </div>
            <div className="w-36">
              <DateInput
                aria-label={t("claim.filter.to")}
                placeholder={t("claim.filter.to")}
                value={params.date_to ?? ""}
                onValueChange={(v, ok) => ok && setParam("date_to", v || undefined)}
              />
            </div>
            <div className="w-44">
              <Select
                aria-label={t("contract.field.status")}
                value={params.status ?? ALL}
                onValueChange={(v) => setParam("status", v === ALL ? undefined : v)}
                options={[
                  { value: ALL, label: `${t("contract.field.status")}: ${t("list.all")}` },
                  ...(["draft", "pending", "approved", "cancelled"] as const).map((s) => ({ value: s, label: t(`status.${s}`) })),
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
