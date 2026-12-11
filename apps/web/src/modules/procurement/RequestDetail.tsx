import { useQueryClient } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router";

import { ApiError, api, call } from "@/api/client";
import { ContextPanel } from "@/app/ContextPanel";
import { DocumentHeader } from "@/app/document/DocumentHeader";
import { useCostCodes } from "@/app/reference";
import { Card, DateText, EmptyState, Skeleton, Table, Td, Th, Tr, formatDate } from "@/design";
import { useI18n } from "@/i18n";

import { QuantityText } from "./parts";
import { Quotes } from "./Quotes";
import { useRequest } from "./RequestForm";

export function RequestDetail() {
  const { id = "" } = useParams();
  const { t, locale } = useI18n();
  const navigate = useNavigate();
  const client = useQueryClient();
  const costCodes = useCostCodes();
  const detail = useRequest(id);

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
  const { request, document, lines } = detail.data;
  const title = `${t("procurement.doc.request")} — ${formatDate(request.request_date, locale)}`;
  const field = (label: string, value: React.ReactNode) => (
    <div>
      <dt className="text-xs text-fg-muted">{label}</dt>
      <dd className="font-semibold text-fg">{value}</dd>
    </div>
  );

  return (
    <div className="flex min-h-full">
      <div className="min-w-0 flex-1 space-y-4 p-6">
        <Link to="/procurement" className="inline-flex items-center gap-1 text-sm text-brand hover:underline">
          <ArrowLeft className="size-4" aria-hidden />
          {t("request.list.title")}
        </Link>
        <DocumentHeader
          title={title}
          document={document}
          amountless
          onChanged={() => void client.invalidateQueries({ queryKey: ["document-owner"] })}
          onEdit={() => navigate(`/procurement/requests/${id}/edit`)}
          onSubmit={(key) =>
            call(
              api.POST("/api/v1/procurement/requests/{request_id}/submit", {
                params: { path: { request_id: id } },
                headers: { "Idempotency-Key": key },
              }),
            )
          }
        />
        <dl className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
          {field(t("request.field.request_date"), <DateText value={request.request_date} />)}
          {field(t("request.field.needed_by"), request.needed_by ? <DateText value={request.needed_by} /> : "—")}
          {field(t("request.field.description"), request.description ?? "—")}
        </dl>
        <Card title={t("request.form.lines")}>
          <Table>
            <thead>
              <tr>
                <Th numeric>#</Th>
                <Th>{t("request.line.description")}</Th>
                <Th numeric>{t("request.line.quantity")}</Th>
                <Th>{t("request.line.cost_code")}</Th>
              </tr>
            </thead>
            <tbody>
              {lines.map((l) => (
                <Tr key={l.id}>
                  <Td numeric>{l.position}</Td>
                  <Td>{l.description}</Td>
                  <Td numeric>
                    <QuantityText value={l.quantity} unit={l.unit} />
                  </Td>
                  <Td>{costCodes.name(l.cost_code_id) ?? "—"}</Td>
                </Tr>
              ))}
            </tbody>
          </Table>
        </Card>
        {document.status === "approved" ? (
          <Quotes requestId={request.id} lines={lines} />
        ) : (
          <p className="text-sm text-fg-muted">{t("quote.after_approval")}</p>
        )}
      </div>
      <ContextPanel documentId={document.id} />
    </div>
  );
}
