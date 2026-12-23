import { useQuery } from "@tanstack/react-query";
import { FileSpreadsheet, FileText, Receipt } from "lucide-react";
import { Link, useNavigate } from "react-router";

import { api, call, type Schemas } from "@/api/client";
import { useProject } from "@/app/project";
import { useParties } from "@/app/reference";
import { Button, Card, DownloadLink, EmptyState, MoneyText, Skeleton, Stat, Table, Td, Th, Tr, PageTitle, StatGrid } from "@/design";
import { useI18n } from "@/i18n";

import { Mismatches } from "./Mismatches";
import { indent, treeOrder } from "./parts";

type Figures = Schemas["CostFiguresOut"];
type Source = Schemas["CostSourceOut"];

const COLUMNS = ["budget", "commitment", "actual", "remaining", "forecast", "variance", "paid"] as const;

const SOURCE_PATH: Record<Source["kind"], string> = {
  contract: "/contract/",
  purchase_order: "/procurement/orders/",
  expense: "/cost/expenses/",
};

export const summaryReport = (projectId: string, lang: string) =>
  `/api/v1/cost/summary.xlsx?${new URLSearchParams({ project_id: projectId, lang })}`;

function FigureCells({ f, strong }: { f: Figures; strong?: boolean }) {
  return (
    <>
      {COLUMNS.map((k) => (
        <Td key={k} numeric>
          <span className={strong ? "font-semibold" : undefined}>
            <MoneyText value={f[k]} />
          </span>
        </Td>
      ))}
    </>
  );
}

export function useProjectCost(projectId: string | undefined) {
  return useQuery({
    queryKey: ["cost", "summary", projectId],
    queryFn: () => call(api.GET("/api/v1/cost/summary", { params: { query: { project_id: projectId ?? "" } } })),
    enabled: Boolean(projectId),
  });
}

/** /cost — budget against commitment, actual and forecast per cost code (VAT excluded). */
export function Summary() {
  const { t, locale } = useI18n();
  const navigate = useNavigate();
  const { current } = useProject();
  const parties = useParties();
  const cost = useProjectCost(current?.id);

  const header = (
    <div className="flex flex-wrap items-center justify-between gap-2">
      <PageTitle>{t("cost.summary.title")}</PageTitle>
      <div className="flex flex-wrap gap-2">
        {current && (
          <DownloadLink href={summaryReport(current.id, locale)} icon={<FileSpreadsheet className="size-4" aria-hidden />}>
            {t("cost.summary.report")}
          </DownloadLink>
        )}
        <Button variant="secondary" icon={<FileText className="size-4" aria-hidden />} onClick={() => navigate("/cost/budgets")}>
          {t("budget.list.title")}
        </Button>
        <Button variant="secondary" icon={<Receipt className="size-4" aria-hidden />} onClick={() => navigate("/cost/expenses")}>
          {t("expense.list.title")}
        </Button>
      </div>
    </div>
  );
  if (!current) {
    return (
      <div className="space-y-4 p-4 sm:p-6">
        {header}
        <EmptyState title={t("shell.project.none")} />
      </div>
    );
  }
  if (cost.isError) {
    return (
      <div className="space-y-4 p-4 sm:p-6">
        {header}
        <EmptyState title={t("list.error")} />
      </div>
    );
  }
  if (!cost.data) {
    return (
      <div className="space-y-4 p-4 sm:p-6" aria-busy>
        {header}
        <Skeleton className="h-24 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }
  const data = cost.data;
  const totals = data.totals;
  const rows = treeOrder(data.rows.map((r) => ({ ...r, id: r.cost_code_id })));
  const over = totals.variance.trim().startsWith("-");

  return (
    <div className="space-y-4 p-4 sm:p-6">
      {header}
      <StatGrid>
        <Stat label={t("cost.figure.budget")} value={<MoneyText value={totals.budget} />} />
        <Stat label={t("cost.figure.commitment")} value={<MoneyText value={totals.commitment} />} />
        <Stat label={t("cost.figure.actual")} value={<MoneyText value={totals.actual} />} />
        <Stat label={t("cost.figure.forecast")} value={<MoneyText value={totals.forecast} />} />
        <Stat label={t("cost.figure.variance")} value={<MoneyText value={totals.variance} />} tone={over ? "warning" : undefined} />
        <Stat label={t("cost.figure.paid")} value={<MoneyText value={totals.paid} />} />
      </StatGrid>
      {!data.budget_id && (
        <p className="rounded-md bg-muted px-3 py-2 text-sm text-fg-muted">
          {t("cost.summary.no_budget")}{" "}
          <Link to="/cost/budgets/new" className="text-brand hover:underline">
            {t("budget.new")}
          </Link>
        </p>
      )}
      <Mismatches items={data.mismatches} />
      <Card title={t("cost.summary.by_code")}>
        <p className="mb-2 text-xs text-fg-muted">{t("cost.summary.vat_note")}</p>
        <Table aria-label={t("cost.summary.by_code")}>
          <thead>
            <tr>
              <Th>{t("request.line.cost_code")}</Th>
              {COLUMNS.map((k) => (
                <Th key={k} numeric>
                  {t(`cost.figure.${k}`)}
                </Th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <Tr key={r.cost_code_id}>
                <Td>
                  <span className={`${indent(r.depth)} ${r.depth === 0 ? "font-semibold" : ""}`}>
                    {r.code} {r.name}
                  </span>
                </Td>
                <FigureCells f={r.total} strong={r.depth === 0} />
              </Tr>
            ))}
            {data.unassigned && (
              <Tr>
                <Td>{t("cost.summary.unassigned")}</Td>
                <FigureCells f={data.unassigned} />
              </Tr>
            )}
            <Tr>
              <Td>
                <span className="font-semibold">{t("cost.summary.total")}</span>
              </Td>
              <FigureCells f={totals} strong />
            </Tr>
          </tbody>
        </Table>
      </Card>
      <Card title={t("cost.summary.sources")}>
        {data.sources.length === 0 ? (
          <p className="text-sm text-fg-muted">{t("cost.summary.no_sources")}</p>
        ) : (
          <Table aria-label={t("cost.summary.sources")}>
            <thead>
              <tr>
                <Th>{t("cost.source.kind")}</Th>
                <Th>{t("contract.field.document_no")}</Th>
                <Th>{t("quote.field.party")}</Th>
                <Th numeric>{t("cost.figure.commitment")}</Th>
                <Th numeric>{t("cost.figure.actual")}</Th>
                <Th numeric>{t("cost.figure.paid")}</Th>
              </tr>
            </thead>
            <tbody>
              {data.sources.map((s) => (
                <Tr key={`${s.kind}-${s.id}`}>
                  <Td>{t(`cost.source.${s.kind}`)}</Td>
                  <Td>
                    <Link to={`${SOURCE_PATH[s.kind]}${s.id}`} className="text-brand hover:underline">
                      {s.number ?? "—"}
                    </Link>
                  </Td>
                  <Td>{parties.name(s.party_id) ?? "—"}</Td>
                  <Td numeric>
                    <MoneyText value={s.commitment} />
                  </Td>
                  <Td numeric>
                    <MoneyText value={s.actual} />
                  </Td>
                  <Td numeric>
                    <MoneyText value={s.paid} />
                  </Td>
                </Tr>
              ))}
            </tbody>
          </Table>
        )}
      </Card>
    </div>
  );
}
