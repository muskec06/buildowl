import { useQueries, type UseQueryResult } from "@tanstack/react-query";
import type { ColumnDef } from "@tanstack/react-table";
import { useCallback, useMemo } from "react";
import { useNavigate } from "react-router";

import { api, call, type Schemas } from "@/api/client";
import { useSavedViews } from "@/app/list/views";
import { useProject } from "@/app/project";
import { Badge, DataTable, MoneyText, PageTitle, PercentText, Skeleton } from "@/design";
import { shiftDecimal } from "@/design/format";
import { useI18n } from "@/i18n";

type Metric = Schemas["MetricOut"];

interface Row {
  id: string;
  code: string;
  name: string;
  /** Missing while its figures are on their way. */
  metrics?: Metric[];
  failed: boolean;
}

function Value({ row, name }: { row: Row; name: string }) {
  const { t } = useI18n();
  if (row.failed) return <span className="text-danger">{t("projects.failed")}</span>;
  if (!row.metrics) return <Skeleton className="ml-auto h-4 w-16" />;
  const metric = row.metrics.find((m) => m.key === name);
  if (!metric) return <span className="text-fg-muted">—</span>; // the module has nothing for this project
  if (metric.kind === "money") return <MoneyText value={metric.value == null ? null : String(metric.value)} />;
  if (metric.value == null) return <span className="text-fg-muted">—</span>;
  const text = metric.kind === "percent" ? <PercentText value={shiftDecimal(String(metric.value), -2)} /> : metric.value;
  if (!metric.alert) return <span className="tabular-nums">{text}</span>;
  return (
    <Badge tone="warning">
      <span className="sr-only">{t("projects.attention")} </span>
      {text}
    </Badge>
  );
}

/** Every open project with the figures its modules give; opening one selects it. Each project
 * is asked on its own, so rows fill as answers come. */
export function ProjectsOverview() {
  const { t, tx } = useI18n();
  const navigate = useNavigate();
  const { projects, select } = useProject();
  const saved = useSavedViews("core.projects");
  const rows = useQueries({
    queries: projects.map((p) => ({
      queryKey: ["projects", "overview", p.id],
      queryFn: () => call(api.GET("/api/v1/shell/projects/{project_id}/overview", { params: { path: { project_id: p.id } } })),
    })),
    combine: useCallback(
      (answers: UseQueryResult<Metric[]>[]): Row[] =>
        projects.map((p, i) => ({ id: p.id, code: p.code, name: p.name, metrics: answers[i]?.data, failed: !!answers[i]?.error })),
      [projects],
    ),
  });

  const columns = useMemo<ColumnDef<Row>[]>(() => {
    // The fullest project first, so a module that has nothing for one project keeps its place.
    const fullest = [...rows].sort((a, b) => (b.metrics?.length ?? 0) - (a.metrics?.length ?? 0));
    const keys = [...new Set(fullest.flatMap((p) => (p.metrics ?? []).map((m) => m.key)))];
    return [
      { id: "code", header: t("projects.code"), accessorKey: "code", meta: { label: t("projects.code"), nowrap: true } },
      { id: "name", header: t("projects.name"), accessorKey: "name", meta: { label: t("projects.name"), card: "title" } },
      ...keys.map((key): ColumnDef<Row> => ({
        id: key,
        header: tx(key),
        accessorFn: (row) => {
          const value = row.metrics?.find((m) => m.key === key)?.value;
          return value == null ? null : String(value);
        },
        cell: ({ row }) => <Value row={row.original} name={key} />,
        enableGlobalFilter: false,
        meta: { label: tx(key), numeric: true, decimal: true },
      })),
    ];
  }, [rows, t, tx]);

  return (
    <div className="space-y-4 p-4 sm:p-6">
      <PageTitle>{t("projects.title")}</PageTitle>
      <DataTable
        label={t("projects.title")}
        columns={columns}
        data={rows}
        getRowId={(p) => p.id}
        state={saved.state}
        onStateChange={saved.setState}
        loading={rows.length > 0 && rows.every((p) => !p.metrics && !p.failed)}
        onRowOpen={(p) => {
          select(p.id);
          navigate("/");
        }}
        empty={{ title: t("projects.empty") }}
      />
    </div>
  );
}
