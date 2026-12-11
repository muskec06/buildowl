import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";

import { api, call } from "@/api/client";
import type { SectionProps } from "@/app/slots";
import { Badge, DateText, MoneyText, Skeleton, StatusBadge, Table, Td, Th, Tr } from "@/design";
import { useI18n } from "@/i18n";

import type { DocStatus } from "./parts";

/** Company detail (slot "supplier.detail"): this company's purchase orders in the project. */
export function SupplierOrders({ entityId, projectId }: SectionProps) {
  const { t } = useI18n();
  const orders = useQuery({
    queryKey: ["procurement", "orders", "party", entityId, projectId],
    queryFn: () =>
      call(api.GET("/api/v1/procurement/orders", { params: { query: { project_id: projectId, party_id: entityId, limit: 100 } } })),
  });
  const rows = [...(orders.data?.items ?? [])].sort((a, b) => b.order_date.localeCompare(a.order_date));
  return (
    <section className="space-y-2" aria-labelledby="supplier-orders">
      <h2 id="supplier-orders" className="text-base font-semibold text-fg">
        {t("order.list.title")}
      </h2>
      {orders.isPending ? (
        <Skeleton className="h-24 w-full" />
      ) : orders.isError ? (
        <p className="text-sm text-danger">{t("list.error")}</p>
      ) : rows.length === 0 ? (
        <p className="text-sm text-fg-muted">{t("order.party.empty")}</p>
      ) : (
        <Table aria-labelledby="supplier-orders">
          <thead>
            <tr>
              <Th>{t("order.field.order_date")}</Th>
              <Th>{t("contract.field.document_no")}</Th>
              <Th numeric>{t("quote.total.gross")}</Th>
              <Th>{t("order.field.delivery")}</Th>
              <Th>{t("contract.field.status")}</Th>
            </tr>
          </thead>
          <tbody>
            {rows.map((o) => (
              <Tr key={o.id}>
                <Td>
                  <Link to={`/procurement/orders/${o.id}`} className="text-brand hover:underline">
                    <DateText value={o.order_date} />
                  </Link>
                </Td>
                <Td>{o.number_series ?? "—"}</Td>
                <Td numeric>
                  <MoneyText value={o.gross} />
                </Td>
                <Td>{o.fully_delivered ? <Badge tone="success">{t("order.delivered_all")}</Badge> : <Badge>{t("order.delivery_open")}</Badge>}</Td>
                <Td>
                  <StatusBadge status={o.status as DocStatus} />
                </Td>
              </Tr>
            ))}
          </tbody>
        </Table>
      )}
    </section>
  );
}
