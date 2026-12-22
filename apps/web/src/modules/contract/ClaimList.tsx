import { createColumnHelper } from "@tanstack/react-table";
import { useMemo } from "react";
import { useNavigate } from "react-router";

import { api, call, type Schemas } from "@/api/client";
import { exportUrl } from "@/app/list/exportUrl";
import { SavedViewPicker } from "@/app/list/SavedViewPicker";
import { useCursorList, useSavedViews, useServerView } from "@/app/list/views";
import { useProject } from "@/app/project";
import { useParties } from "@/app/reference";
import { DataTable, DateInput, DateText, MoneyText, Select, StatusBadge, PageTitle } from "@/design";
import { useI18n } from "@/i18n";

type Claim = Schemas["ClaimOut"];
type Status = "draft" | "pending" | "approved" | "cancelled";
const ALL = "__all__";

/** Project-level claim list: period and status filters, saved views (D-089). */
export function ClaimList() {
  const { t, locale } = useI18n();
  const navigate = useNavigate();
  const { current } = useProject();
  const parties = useParties();
  const saved = useSavedViews("contract.claims");
  const params = saved.state.params ?? {};
  const setParam = (name: string, value: string | undefined) => {
    const next = { ...params };
    if (value) next[name] = value;
    else delete next[name];
    saved.setState({ ...saved.state, params: next });
  };
  const query = {
    project_id: current?.id,
    period_from: params.period_from,
    period_to: params.period_to,
    status: params.status as Status | undefined,
  };
  const view = useServerView(saved.state);
  const list = useCursorList(["contract", "claims", "project", query], (cursor) =>
    call(api.GET("/api/v1/contract/claims", { params: { query: { ...query, ...view, cursor, limit: 100 } } })),
    { view },
  );

  const columns = useMemo(() => {
    const c = createColumnHelper<Claim>();
    const money = (key: "gross" | "total_deductions" | "payable") =>
      c.accessor(key, {
        header: t(`claim.field.${key}`),
        meta: { label: t(`claim.field.${key}`), numeric: true, decimal: true },
        cell: (v) => <MoneyText value={v.getValue()} />,
      });
    return [
      c.accessor("period_end", {
        header: t("claim.field.period_end"),
        meta: { label: t("claim.field.period_end") },
        cell: (v) => <DateText value={v.getValue()} />,
      }),
      c.accessor("contract_number", { header: t("contract.field.number"), meta: { label: t("contract.field.number") } }),
      c.accessor((r) => parties.name(r.party_id) ?? "", { id: "party", header: t("contract.field.party"), meta: { label: t("contract.field.party"), card: "title" } }),
      c.accessor("claim_no", { header: t("claim.field.claim_no"), meta: { label: t("claim.field.claim_no") }, cell: (v) => v.getValue() ?? "—" }),
      c.accessor("number_series", {
        header: t("contract.field.document_no"),
        meta: { label: t("contract.field.document_no"), nowrap: true },
        cell: (v) => v.getValue() ?? "—",
      }),
      money("gross"),
      money("total_deductions"),
      money("payable"),
      c.accessor("status", {
        header: t("contract.field.status"),
        meta: { label: t("contract.field.status") },
        cell: (v) => <StatusBadge status={v.getValue() as Status} />,
      }),
    ];
  }, [t, parties]);

  return (
    <div className="space-y-4 p-4 sm:p-6">
      <PageTitle>{t("claim.list.title")}</PageTitle>
      <DataTable
        label={t("claim.list.title")}
        columns={columns}
        data={list.rows}
        getRowId={(r) => r.id}
        exportHref={(view) => exportUrl("/api/v1/contract/export/claims.xlsx", query, view, locale)}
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
        onRowOpen={(r) => navigate(`/contract/claims/${r.id}`)}
        empty={{ title: t("claim.list.empty.project") }}
        toolbar={
          <>
            <div className="w-36">
              <DateInput
                aria-label={t("claim.filter.from")}
                placeholder={t("claim.filter.from")}
                value={params.period_from ?? ""}
                onValueChange={(v, ok) => ok && setParam("period_from", v || undefined)}
              />
            </div>
            <div className="w-36">
              <DateInput
                aria-label={t("claim.filter.to")}
                placeholder={t("claim.filter.to")}
                value={params.period_to ?? ""}
                onValueChange={(v, ok) => ok && setParam("period_to", v || undefined)}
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
