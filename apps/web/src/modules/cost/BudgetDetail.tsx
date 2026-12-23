import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router";

import { ApiError, api, call } from "@/api/client";
import { DocumentPage } from "@/app/document/DocumentPage";
import { DocumentHeader } from "@/app/document/DocumentHeader";
import { useCostCodes } from "@/app/reference";
import { Card, EmptyState, MoneyText, Skeleton, Table, Td, Th, Tr } from "@/design";
import { useI18n } from "@/i18n";

import { useBudget } from "./BudgetForm";
import { Mismatches } from "./Mismatches";
import { indent, treeOrder } from "./parts";

export function BudgetDetail() {
  const { id = "" } = useParams();
  const { t } = useI18n();
  const navigate = useNavigate();
  const client = useQueryClient();
  const costCodes = useCostCodes();
  const detail = useBudget(id);
  const mismatches = useQuery({
    queryKey: ["cost", "mismatches", id],
    queryFn: () => call(api.GET("/api/v1/cost/budgets/{budget_id}/mismatches", { params: { path: { budget_id: id } } })),
  });

  if (detail.error) {
    const missing = detail.error instanceof ApiError && detail.error.status === 404;
    return <EmptyState title={t(missing ? "error.not_found" : "list.error")} />;
  }
  if (!detail.data) {
    return (
      <div className="space-y-3 p-6" aria-busy>
        <Skeleton className="h-10 w-80" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }
  const { budget, document, rollup } = detail.data;
  const known = new Map(costCodes.codes.map((c) => [c.id, c]));
  const rows = treeOrder(
    rollup.map((r) => {
      const code = known.get(r.cost_code_id);
      return { ...r, id: r.cost_code_id, parent_id: code?.parent_id ?? null, code: code?.code ?? "", name: code?.name ?? "—" };
    }),
  );

  return (
    <DocumentPage document={document}>
      <Link to="/cost/budgets" className="inline-flex items-center gap-1 text-sm text-brand hover:underline">
        <ArrowLeft className="size-4" aria-hidden />
        {t("budget.list.title")}
      </Link>
      <DocumentHeader
        title={t("cost.doc.budget")}
        document={document}
        onChanged={() => void client.invalidateQueries({ queryKey: ["document-owner"] })}
        onEdit={() => navigate(`/cost/budgets/${id}/edit`)}
        onSubmit={(key) =>
          call(
            api.POST("/api/v1/cost/budgets/{budget_id}/submit", {
              params: { path: { budget_id: id } },
              headers: { "Idempotency-Key": key },
            }),
          )
        }
      />
      <dl className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-3">
        <div>
          <dt className="text-xs text-fg-muted">{t("request.field.description")}</dt>
          <dd className="font-semibold text-fg">{budget.description ?? "—"}</dd>
        </div>
        <div>
          <dt className="text-xs text-fg-muted">{t("budget.field.total")}</dt>
          <dd className="font-semibold text-fg">
            <MoneyText value={budget.total} />
          </dd>
        </div>
        <div>
          <dt className="text-xs text-fg-muted">{t("budget.field.revision_of")}</dt>
          <dd className="font-semibold text-fg">
            {budget.revision_of ? (
              <Link to={`/cost/budgets/${budget.revision_of}`} className="text-brand hover:underline">
                {t("budget.previous")}
              </Link>
            ) : (
              "—"
            )}
          </dd>
        </div>
      </dl>
      <Mismatches items={document.status === "cancelled" ? [] : mismatches.data} />
      <Card title={t("budget.form.lines")}>
        <Table aria-label={t("budget.form.lines")}>
          <thead>
            <tr>
              <Th>{t("request.line.cost_code")}</Th>
              <Th numeric>{t("budget.field.amount")}</Th>
              <Th numeric>{t("budget.field.rolled")}</Th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <Tr key={r.cost_code_id}>
                <Td>
                  <span className={indent(r.depth)}>
                    {r.code} {r.name}
                  </span>
                </Td>
                <Td numeric>
                  <MoneyText value={r.own} />
                </Td>
                <Td numeric>
                  <MoneyText value={r.total} />
                </Td>
              </Tr>
            ))}
          </tbody>
        </Table>
      </Card>
    </DocumentPage>
  );
}
