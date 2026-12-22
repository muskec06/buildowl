import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router";

import { ApiError, api, call } from "@/api/client";
import { DocumentPage } from "@/app/document/DocumentPage";
import { DocumentHeader } from "@/app/document/DocumentHeader";
import { useParties } from "@/app/reference";
import { Badge, Card, DateText, EmptyState, MoneyText, PrintFields, PrintTable, Skeleton, Table, Td, Th, Tr, formatDate } from "@/design";
import { useI18n } from "@/i18n";

import { Deliveries } from "./Deliveries";
import { PriceText, QuantityText, vatLabel } from "./parts";

export function useOrder(id: string) {
  return useQuery({
    queryKey: ["document-owner", "procurement-order", id],
    queryFn: () => call(api.GET("/api/v1/procurement/orders/{order_id}", { params: { path: { order_id: id } } })),
  });
}

/** Purchase order: document header (approval), lines with delivered / open quantities. */
export function OrderDetail() {
  const { id = "" } = useParams();
  const { t, locale } = useI18n();
  const navigate = useNavigate();
  const client = useQueryClient();
  const parties = useParties();
  const detail = useOrder(id);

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
  const { order, document, lines } = detail.data;
  const title = [t("procurement.doc.order"), parties.name(order.party_id), formatDate(order.order_date, locale)]
    .filter(Boolean)
    .join(" — ");
  const field = (label: string, value: React.ReactNode) => (
    <div>
      <dt className="text-xs text-fg-muted">{label}</dt>
      <dd className="font-semibold text-fg">{value}</dd>
    </div>
  );

  return (
    <DocumentPage document={document}>
      <Link
        to={order.request_id ? `/procurement/requests/${order.request_id}` : "/procurement/orders"}
        className="inline-flex items-center gap-1 text-sm text-brand hover:underline"
      >
        <ArrowLeft className="size-4" aria-hidden />
        {order.request_id ? t("procurement.doc.request") : t("order.list.title")}
      </Link>
      <DocumentHeader
        title={title}
        document={document}
        onChanged={() => void client.invalidateQueries({ queryKey: ["document-owner"] })}
        printout={{
          heading: t("procurement.doc.order"),
          partyId: order.party_id,
          role: t("print.role.seller"),
          content: (
            <>
              <PrintFields
                items={[
                  { label: t("order.field.order_date"), value: <DateText value={order.order_date} /> },
                  { label: t("order.field.delivery_due"), value: order.delivery_due && <DateText value={order.delivery_due} /> },
                ]}
              />
              <PrintTable
                columns={[
                  { label: "#", numeric: true },
                  { label: t("request.line.description") },
                  { label: t("request.line.quantity"), numeric: true },
                  { label: t("quote.field.unit_price"), numeric: true },
                  { label: t("quote.field.vat_rate"), numeric: true },
                  { label: t("quote.total.net"), numeric: true },
                ]}
                rows={lines.map((l) => ({
                  key: l.id,
                  cells: [
                    l.position,
                    l.description,
                    <QuantityText key="q" value={l.quantity} unit={l.unit} />,
                    <PriceText key="p" value={l.unit_price} />,
                    vatLabel(l.vat_rate),
                    <MoneyText key="n" value={l.net} />,
                  ],
                }))}
              />
              <PrintFields
                items={[
                  { label: t("quote.total.net"), value: <MoneyText value={order.net} /> },
                  { label: t("print.vat"), value: <MoneyText value={order.vat} /> },
                  { label: t("quote.total.gross"), value: <MoneyText value={order.gross} /> },
                  { label: t("order.field.note"), value: order.note },
                ]}
              />
            </>
          ),
        }}
        onEdit={() => navigate(`/procurement/orders/${id}/edit`)}
        onSubmit={(key) =>
          call(
            api.POST("/api/v1/procurement/orders/{order_id}/submit", {
              params: { path: { order_id: id } },
              headers: { "Idempotency-Key": key },
            }),
          )
        }
      />
      <dl className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
        {field(t("quote.field.party"), parties.name(order.party_id) ?? "—")}
        {field(t("order.field.order_date"), <DateText value={order.order_date} />)}
        {field(t("order.field.delivery_due"), order.delivery_due ? <DateText value={order.delivery_due} /> : "—")}
        {field(t("quote.total.net"), <MoneyText value={order.net} />)}
        {field(t("quote.total.gross"), <MoneyText value={order.gross} />)}
        {field(t("order.field.note"), order.note ?? "—")}
      </dl>
      <Card title={t("request.form.lines")}>
        <Table>
          <thead>
            <tr>
              <Th numeric>#</Th>
              <Th>{t("request.line.description")}</Th>
              <Th numeric>{t("request.line.quantity")}</Th>
              <Th numeric>{t("quote.field.unit_price")}</Th>
              <Th numeric>{t("quote.field.vat_rate")}</Th>
              <Th numeric>{t("quote.total.net")}</Th>
              <Th numeric>{t("order.line.delivered")}</Th>
              <Th numeric>{t("order.line.open")}</Th>
            </tr>
          </thead>
          <tbody>
            {lines.map((l) => (
              <Tr key={l.id}>
                <Td numeric>{l.position}</Td>
                <Td>
                  {l.description}
                  {l.exceeds_request && (
                    <span className="ml-2">
                      <Badge tone="warning">{t("order.exceeds_request")}</Badge>
                    </span>
                  )}
                </Td>
                <Td numeric>
                  <QuantityText value={l.quantity} unit={l.unit} />
                </Td>
                <Td numeric>
                  <PriceText value={l.unit_price} />
                </Td>
                <Td numeric>{vatLabel(l.vat_rate)}</Td>
                <Td numeric>
                  <MoneyText value={l.net} />
                </Td>
                <Td numeric>
                  <QuantityText value={l.delivered} />
                </Td>
                <Td numeric>
                  <QuantityText value={l.open} />
                </Td>
              </Tr>
            ))}
          </tbody>
        </Table>
      </Card>
      <Deliveries orderId={order.id} approved={document.status === "approved"} lines={lines} />
    </DocumentPage>
  );
}
