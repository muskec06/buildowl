import { createColumnHelper } from "@tanstack/react-table";
import { useMemo } from "react";
import { useNavigate } from "react-router";

import { api, call, type Schemas } from "@/api/client";
import { useProject } from "@/app/project";
import { useCostCodes, useParties } from "@/app/reference";
import { exportUrl } from "@/app/list/exportUrl";
import { SavedViewPicker } from "@/app/list/SavedViewPicker";
import { useCursorList, useSavedViews, useServerView } from "@/app/list/views";
import { Plus } from "lucide-react";

import { Button, DataTable, DateText, MoneyText, Select, StatusBadge, PageTitle } from "@/design";
import { useI18n } from "@/i18n";

type Contract = Schemas["ContractOut"];
type Status = "draft" | "pending" | "approved" | "cancelled";

const ALL = "__all__";
const PAGE = 100;

function FilterSelect({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: string | undefined;
  options: { value: string; label: string }[];
  onChange: (value: string | undefined) => void;
}) {
  const { t } = useI18n();
  return (
    <div className="w-44">
      <Select
        aria-label={label}
        value={value ?? ALL}
        onValueChange={(v) => onChange(v === ALL ? undefined : v)}
        options={[{ value: ALL, label: `${label}: ${t("list.all")}` }, ...options]}
      />
    </div>
  );
}

export function ContractList() {
  const { t, locale } = useI18n();
  const navigate = useNavigate();
  const { current, can } = useProject();
  const parties = useParties();
  const units = useCostCodes();
  const saved = useSavedViews("contract.contracts");
  const params = saved.state.params ?? {};
  const setParam = (name: string, value: string | undefined) => {
    const next = { ...params };
    if (value) next[name] = value;
    else delete next[name];
    saved.setState({ ...saved.state, params: next });
  };

  const query = { ...params, project_id: current?.id };
  const view = useServerView(saved.state);
  const list = useCursorList(["contract", "contracts", query], (cursor) =>
    call(
      api.GET("/api/v1/contract/contracts", {
        params: { query: { ...query, ...view, status: params.status as Status | undefined, cursor, limit: PAGE } },
      }),
    ),
    { view },
  );

  const masked = list.rows.length > 0 && list.rows.every((r) => r.amount === null);
  const columns = useMemo(() => {
    const c = createColumnHelper<Contract>();
    const cols = [
      c.accessor("number", { header: t("contract.field.number"), meta: { label: t("contract.field.number") } }),
      c.accessor((r) => parties.name(r.party_id) ?? "", {
        id: "party",
        header: t("contract.field.party"),
        meta: { label: t("contract.field.party"), card: "title" },
      }),
      c.accessor((r) => units.name(r.unit_id) ?? "", {
        id: "unit",
        header: t("contract.field.unit"),
        meta: { label: t("contract.field.unit") },
      }),
      c.accessor("contract_date", {
        header: t("contract.field.contract_date"),
        meta: { label: t("contract.field.contract_date") },
        cell: (v) => <DateText value={v.getValue()} />,
      }),
      c.accessor("end_date", {
        header: t("contract.field.end_date"),
        meta: { label: t("contract.field.end_date") },
        cell: (v) => <DateText value={v.getValue()} />,
      }),
      // Amount permission missing (D-076): the column is dropped, not shown as dots.
      ...(masked
        ? []
        : [
            c.accessor("amount", {
              header: t("contract.field.amount"),
              meta: { label: t("contract.field.amount"), numeric: true, decimal: true },
              cell: (v) => <MoneyText value={v.getValue()} />,
            }),
          ]),
      c.accessor("number_series", {
        header: t("contract.field.document_no"),
        meta: { label: t("contract.field.document_no"), nowrap: true },
        cell: (v) => v.getValue() ?? "—",
      }),
      c.accessor("status", {
        header: t("contract.field.status"),
        meta: { label: t("contract.field.status") },
        cell: (v) => <StatusBadge status={v.getValue() as Status} />,
      }),
    ];
    return cols;
  }, [t, parties, units, masked]);

  return (
    <div className="space-y-4 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <PageTitle>{t("contract.list.title")}</PageTitle>
        {current && can("contract.write") && (
          <Button icon={<Plus className="size-4" aria-hidden />} onClick={() => navigate("/contract/new")}>
            {t("contract.new")}
          </Button>
        )}
      </div>
      <DataTable
        label={t("contract.list.title")}
        columns={columns}
        data={list.rows}
        getRowId={(r) => r.id}
        exportHref={(view) => exportUrl("/api/v1/contract/export/contracts.xlsx", query, view, locale)}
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
        onRowOpen={(r) => navigate(`/contract/${r.id}`)}
        empty={{ title: t("contract.list.empty"), body: t("contract.list.empty.body") }}
        toolbar={
          <>
            <FilterSelect
              label={t("contract.field.party")}
              value={params.party_id}
              onChange={(v) => setParam("party_id", v)}
              options={parties.parties.map((p) => ({ value: p.id, label: p.name }))}
            />
            <FilterSelect
              label={t("contract.field.unit")}
              value={params.unit_id}
              onChange={(v) => setParam("unit_id", v)}
              options={units.units.map((u) => ({ value: u.id, label: u.name }))}
            />
            <FilterSelect
              label={t("contract.field.status")}
              value={params.status}
              onChange={(v) => setParam("status", v)}
              options={(["draft", "pending", "approved", "cancelled"] as const).map((s) => ({ value: s, label: t(`status.${s}`) }))}
            />
            <SavedViewPicker saved={saved} />
          </>
        }
      />
    </div>
  );
}
