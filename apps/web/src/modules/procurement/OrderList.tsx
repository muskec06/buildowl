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
import { Badge, Button, DataTable, DateText, MoneyText, Select, StatusBadge, PageTitle } from "@/design";
import { useI18n } from "@/i18n";

import { DOC_STATUSES, type DocStatus } from "./parts";

type Order = Schemas["OrderOut"];
const ALL = "__all__";

/** Purchase orders of the current project. */
export function OrderList() {
  const { t, locale } = useI18n();
  const navigate = useNavigate();
  const { current, can } = useProject();
  const parties = useParties();
  const saved = useSavedViews("procurement.orders");
  const status = saved.state.params?.status as DocStatus | undefined;
  const query = { project_id: current?.id, status };
  const view = useServerView(saved.state);
  const list = useCursorList(["procurement", "orders", query], (cursor) =>
    call(api.GET("/api/v1/procurement/orders", { params: { query: { ...query, ...view, cursor, limit: 100 } } })),
    { view },
  );

  const columns = useMemo(() => {
    const c = createColumnHelper<Order>();
    return [
      c.accessor("order_date", {
        header: t("order.field.order_date"),
        meta: { label: t("order.field.order_date") },
        cell: (v) => <DateText value={v.getValue()} />,
      }),
      c.accessor("number_series", {
        header: t("contract.field.document_no"),
        meta: { label: t("contract.field.document_no"), nowrap: true },
        cell: (v) => v.getValue() ?? "—",
      }),
      c.accessor((r) => parties.name(r.party_id) ?? "", {
        id: "party",
        header: t("quote.field.party"),
        meta: { label: t("quote.field.party"), card: "title" },
      }),
      c.accessor("gross", {
        header: t("quote.total.gross"),
        meta: { label: t("quote.total.gross"), numeric: true, decimal: true },
        cell: (v) => <MoneyText value={v.getValue()} />,
      }),
      c.accessor("delivery_due", {
        header: t("order.field.delivery_due"),
        meta: { label: t("order.field.delivery_due") },
        cell: (v) => (v.getValue() ? <DateText value={v.getValue()!} /> : "—"),
      }),
      c.accessor("fully_delivered", {
        header: t("order.field.delivery"),
        meta: { label: t("order.field.delivery") },
        cell: (v) =>
          v.getValue() ? <Badge tone="success">{t("order.delivered_all")}</Badge> : <Badge>{t("order.delivery_open")}</Badge>,
      }),
      c.accessor("status", {
        header: t("contract.field.status"),
        meta: { label: t("contract.field.status") },
        cell: (v) => <StatusBadge status={v.getValue() as DocStatus} />,
      }),
    ];
  }, [t, parties]);

  return (
    <div className="space-y-4 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <PageTitle>{t("order.list.title")}</PageTitle>
        {current && can("procurement.order.write") && (
          <Button icon={<Plus className="size-4" aria-hidden />} onClick={() => navigate("/procurement/orders/new")}>
            {t("order.new")}
          </Button>
        )}
      </div>
      <DataTable
        label={t("order.list.title")}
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
        onRowOpen={(r) => navigate(`/procurement/orders/${r.id}`)}
        exportHref={(view) => exportUrl("/api/v1/procurement/export/orders.xlsx", query, view, locale)}
        empty={{ title: t("order.list.empty") }}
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
