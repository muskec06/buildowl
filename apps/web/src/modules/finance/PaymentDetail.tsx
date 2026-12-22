import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router";

import { ApiError, api, call } from "@/api/client";
import { DocumentPage } from "@/app/document/DocumentPage";
import { DocumentHeader } from "@/app/document/DocumentHeader";
import { useParties } from "@/app/reference";
import { Badge, Card, DateText, EmptyState, MoneyText, PrintFields, PrintTable, Skeleton, Table, Td, Th, Tr, formatDate } from "@/design";
import { useI18n } from "@/i18n";

import { targetLabel } from "./parts";

export function PaymentDetail() {
  const { id = "" } = useParams();
  const { t, locale } = useI18n();
  const navigate = useNavigate();
  const client = useQueryClient();
  const parties = useParties();
  const detail = useQuery({
    queryKey: ["document-owner", "payment", id],
    queryFn: () => call(api.GET("/api/v1/finance/payments/{payment_id}", { params: { path: { payment_id: id } } })),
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
  const { payment, document, allocations } = detail.data;
  const title = [t("finance.doc.payment"), parties.name(payment.party_id), formatDate(payment.payment_date, locale)]
    .filter(Boolean)
    .join(" — ");
  const refresh = () => client.invalidateQueries({ queryKey: ["document-owner"] });
  const field = (label: string, value: React.ReactNode) => (
    <div>
      <dt className="text-xs text-fg-muted">{label}</dt>
      <dd className="font-semibold text-fg">{value}</dd>
    </div>
  );

  return (
    <DocumentPage document={document}>
      <Link to="/finance" className="inline-flex items-center gap-1 text-sm text-brand hover:underline">
        <ArrowLeft className="size-4" aria-hidden />
        {t("payment.list.title")}
      </Link>
      <DocumentHeader
        title={title}
        document={document}
        onChanged={() => void refresh()}
        printout={{
          heading: t("finance.doc.payment"),
          partyId: payment.party_id,
          role: t("print.role.payee"),
          content: (
            <>
              <PrintFields
                items={[
                  { label: t("payment.field.payment_date"), value: <DateText value={payment.payment_date} /> },
                  { label: t("payment.field.amount"), value: <MoneyText value={payment.amount} /> },
                  { label: t("payment.field.method"), value: t(`payment.method.${payment.method}`) },
                  { label: t("payment.field.reference"), value: payment.reference },
                  { label: t("payment.field.unallocated"), value: allocations.length > 0 && <MoneyText value={payment.unallocated} /> },
                  { label: t("payment.field.description"), value: payment.description },
                ]}
              />
              {allocations.length > 0 && (
                <PrintTable
                  columns={[{ label: t("payment.alloc.target") }, { label: t("payment.alloc.amount"), numeric: true }]}
                  rows={allocations.map((a) => ({
                    key: `${a.kind}:${a.target_id}`,
                    cells: [targetLabel(t, locale, a), <MoneyText key="v" value={a.amount} />],
                  }))}
                />
              )}
            </>
          ),
        }}
        onEdit={() => navigate(`/finance/payments/${id}/edit`)}
        onSubmit={(key) =>
          call(
            api.POST("/api/v1/finance/payments/{payment_id}/submit", {
              params: { path: { payment_id: id } },
              headers: { "Idempotency-Key": key },
            }),
          )
        }
      />
      <dl className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
        {field(t("payment.field.party"), parties.name(payment.party_id) ?? "—")}
        {field(t("payment.field.payment_date"), <DateText value={payment.payment_date} />)}
        {field(t("payment.field.amount"), <MoneyText value={payment.amount} />)}
        {field(t("payment.field.method"), t(`payment.method.${payment.method}`))}
        {field(t("payment.field.reference"), payment.reference ?? "—")}
        {field(t("payment.field.allocated"), <MoneyText value={payment.allocated} />)}
        {field(t("payment.field.unallocated"), <MoneyText value={payment.unallocated} />)}
        {field(t("payment.field.description"), payment.description ?? "—")}
      </dl>
      <Card title={t("payment.form.allocations")}>
        {allocations.length === 0 ? (
          <p className="text-sm text-fg-muted">{t("payment.alloc.none")}</p>
        ) : (
          <Table>
            <thead>
              <tr>
                <Th>{t("payment.alloc.target")}</Th>
                <Th numeric>{t("payment.alloc.due")}</Th>
                <Th numeric>{t("payment.alloc.open")}</Th>
                <Th numeric>{t("payment.alloc.amount")}</Th>
              </tr>
            </thead>
            <tbody>
              {allocations.map((a) => (
                <Tr key={`${a.kind}:${a.target_id}`}>
                  <Td>
                    {targetLabel(t, locale, a)}
                    {a.exceeds_debt && (
                      <span className="ml-2">
                        <Badge tone="warning">{t("payment.alloc.exceeds")}</Badge>
                      </span>
                    )}
                  </Td>
                  <Td numeric>
                    <MoneyText value={a.due} />
                  </Td>
                  <Td numeric>
                    <MoneyText value={a.open} />
                  </Td>
                  <Td numeric>
                    <MoneyText value={a.amount} />
                  </Td>
                </Tr>
              ))}
            </tbody>
          </Table>
        )}
      </Card>
    </DocumentPage>
  );
}
