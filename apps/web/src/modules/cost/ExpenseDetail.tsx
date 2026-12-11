import { useQueryClient } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import type { ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { ApiError, api, call } from "@/api/client";
import { ContextPanel } from "@/app/ContextPanel";
import { DocumentHeader } from "@/app/document/DocumentHeader";
import { useCostCodes, useParties } from "@/app/reference";
import { DateText, EmptyState, MoneyText, Skeleton } from "@/design";
import { useI18n } from "@/i18n";

import { useExpense } from "./ExpenseForm";
import { vatLabel } from "./parts";

export function ExpenseDetail() {
  const { id = "" } = useParams();
  const { t } = useI18n();
  const navigate = useNavigate();
  const client = useQueryClient();
  const costCodes = useCostCodes();
  const parties = useParties();
  const detail = useExpense(id);

  if (detail.error) {
    const missing = detail.error instanceof ApiError && detail.error.status === 404;
    return <EmptyState title={t(missing ? "error.not_found" : "list.error")} />;
  }
  if (!detail.data) {
    return (
      <div className="space-y-3 p-6" aria-busy>
        <Skeleton className="h-10 w-80" />
        <Skeleton className="h-40 w-full" />
      </div>
    );
  }
  const { expense, document } = detail.data;
  const field = (label: string, value: ReactNode) => (
    <div>
      <dt className="text-xs text-fg-muted">{label}</dt>
      <dd className="font-semibold text-fg">{value}</dd>
    </div>
  );

  return (
    <div className="flex min-h-full">
      <div className="min-w-0 flex-1 space-y-4 p-6">
        <Link to="/cost/expenses" className="inline-flex items-center gap-1 text-sm text-brand hover:underline">
          <ArrowLeft className="size-4" aria-hidden />
          {t("expense.list.title")}
        </Link>
        <DocumentHeader
          title={`${t("cost.doc.expense")} — ${expense.description}`}
          document={document}
          onChanged={() => void client.invalidateQueries({ queryKey: ["document-owner"] })}
          onEdit={() => navigate(`/cost/expenses/${id}/edit`)}
          onSubmit={(key) =>
            call(
              api.POST("/api/v1/cost/expenses/{expense_id}/submit", {
                params: { path: { expense_id: id } },
                headers: { "Idempotency-Key": key },
              }),
            )
          }
        />
        <dl className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
          {field(t("expense.field.expense_date"), <DateText value={expense.expense_date} />)}
          {field(t("request.line.cost_code"), costCodes.name(expense.cost_code_id) ?? "—")}
          {field(t("quote.field.party"), parties.name(expense.party_id) ?? "—")}
          {field(t("expense.field.reference"), expense.reference ?? "—")}
          {field(t("expense.field.net"), <MoneyText value={expense.net} />)}
          {field(`${t("quote.field.vat_rate")} ${vatLabel(expense.vat_rate)}`, <MoneyText value={expense.vat} />)}
          {field(t("expense.field.gross"), <MoneyText value={expense.gross} />)}
        </dl>
      </div>
      <ContextPanel documentId={document.id} />
    </div>
  );
}
