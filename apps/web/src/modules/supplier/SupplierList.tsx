import { useQuery } from "@tanstack/react-query";
import { createColumnHelper } from "@tanstack/react-table";
import { Plus } from "lucide-react";
import { useMemo } from "react";
import { useNavigate } from "react-router";

import { api, call, type Schemas } from "@/api/client";
import { SavedViewPicker } from "@/app/list/SavedViewPicker";
import { exportUrl } from "@/app/list/exportUrl";
import { useSavedViews } from "@/app/list/views";
import { useProject } from "@/app/project";
import { Badge, Button, Checkbox, DataTable, Select, PageTitle } from "@/design";
import { useI18n } from "@/i18n";

import { PARTY_ROLES, useRoleLabel } from "./parts";

type Row = Schemas["SupplierRow"];
const ALL = "__all__";

/** Company cards with role/category filters and document warnings. */
export function SupplierList() {
  const { t, locale } = useI18n();
  const navigate = useNavigate();
  const { can } = useProject();
  const roleLabel = useRoleLabel();
  const saved = useSavedViews("supplier.list");
  const params = saved.state.params ?? {};
  const setParam = (name: string, value: string | undefined) => {
    const next = { ...params };
    if (value) next[name] = value;
    else delete next[name];
    saved.setState({ ...saved.state, params: next });
  };
  const query = {
    role: params.role,
    category: params.category,
    documents: params.expired === "1" ? ("expired" as const) : undefined,
  };
  const list = useQuery({
    queryKey: ["supplier", "list", query],
    queryFn: () => call(api.GET("/api/v1/supplier/suppliers", { params: { query } })),
  });
  const categories = useQuery({
    queryKey: ["supplier", "categories"],
    queryFn: () => call(api.GET("/api/v1/supplier/categories")),
  });

  const columns = useMemo(() => {
    const c = createColumnHelper<Row>();
    return [
      c.accessor("name", { header: t("supplier.field.name"), meta: { label: t("supplier.field.name"), card: "title" } }),
      c.accessor((r) => roleLabel(r.roles), { id: "roles", header: t("supplier.field.roles"), meta: { label: t("supplier.field.roles") } }),
      c.accessor((r) => r.categories.join(", "), {
        id: "categories",
        header: t("supplier.field.categories"),
        meta: { label: t("supplier.field.categories") },
      }),
      c.accessor("tax_no", { header: t("supplier.field.tax_no"), meta: { label: t("supplier.field.tax_no") }, cell: (v) => v.getValue() ?? "—" }),
      c.accessor("phone", { header: t("supplier.field.phone"), meta: { label: t("supplier.field.phone") }, cell: (v) => v.getValue() ?? "—" }),
      c.accessor((r) => r.expired_documents * 1000 + r.expiring_documents, {
        id: "documents",
        header: t("supplier.field.documents"),
        meta: { label: t("supplier.field.documents") },
        cell: (v) => {
          const r = v.row.original;
          if (r.expired_documents + r.expiring_documents === 0) return "—";
          return (
            <span className="inline-flex flex-wrap gap-1">
              {r.expired_documents > 0 && <Badge tone="danger">{t("supplier.docs.expired", { count: r.expired_documents })}</Badge>}
              {r.expiring_documents > 0 && <Badge tone="warning">{t("supplier.docs.expiring", { count: r.expiring_documents })}</Badge>}
            </span>
          );
        },
      }),
    ];
  }, [t, roleLabel]);

  return (
    <div className="space-y-4 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <PageTitle>{t("supplier.list.title")}</PageTitle>
        {can("core.parties.write") && (
          <Button icon={<Plus className="size-4" aria-hidden />} onClick={() => navigate("/supplier/new")}>
            {t("supplier.new")}
          </Button>
        )}
      </div>
      <DataTable
        label={t("supplier.list.title")}
        columns={columns}
        data={list.data ?? []}
        getRowId={(r) => r.party_id}
        state={saved.state}
        onStateChange={saved.setState}
        loading={list.isPending}
        error={list.error ? t("list.error") : undefined}
        onRetry={() => void list.refetch()}
        onRowOpen={(r) => navigate(`/supplier/${r.party_id}`)}
        exportHref={(view) => exportUrl("/api/v1/supplier/export/suppliers.xlsx", query, view, locale)}
        empty={{ title: t("supplier.list.empty") }}
        toolbar={
          <>
            <div className="w-40">
              <Select
                aria-label={t("supplier.field.roles")}
                value={params.role ?? ALL}
                onValueChange={(v) => setParam("role", v === ALL ? undefined : v)}
                options={[
                  { value: ALL, label: `${t("supplier.field.roles")}: ${t("list.all")}` },
                  ...PARTY_ROLES.map((r) => ({ value: r, label: t(`party.role.${r}`) })),
                ]}
              />
            </div>
            <div className="w-44">
              <Select
                aria-label={t("supplier.field.categories")}
                value={params.category ?? ALL}
                onValueChange={(v) => setParam("category", v === ALL ? undefined : v)}
                options={[
                  { value: ALL, label: `${t("supplier.field.categories")}: ${t("list.all")}` },
                  ...(categories.data ?? []).map((c) => ({ value: c, label: c })),
                ]}
              />
            </div>
            <Checkbox
              label={t("supplier.filter.expired")}
              checked={params.expired === "1"}
              onChange={(e) => setParam("expired", e.target.checked ? "1" : undefined)}
            />
            <SavedViewPicker saved={saved} />
          </>
        }
      />
    </div>
  );
}
