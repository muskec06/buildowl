import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";

import { api, call } from "@/api/client";
import type { WidgetProps } from "@/app/dashboard/types";
import { useParties } from "@/app/reference";
import { Badge, DateText, MoneyText, Skeleton, Stat, Table, Td, Th, Tr } from "@/design";
import { useI18n } from "@/i18n";

/** Open orders tile: approved orders still waiting for goods, overdue ones marked. */
export function OpenOrders({ projectId }: WidgetProps) {
  const { t } = useI18n();
  const parties = useParties();
  const open = useQuery({
    queryKey: ["procurement", "open-orders", projectId],
    queryFn: () => call(api.GET("/api/v1/procurement/open-orders", { params: { query: { project_id: projectId } } })),
  });
  if (open.isPending) return <Skeleton className="h-48" />;
  if (open.isError) return <p className="text-sm text-danger">{t("dashboard.error")}</p>;
  const data = open.data;
  return (
    <div className="space-y-3" data-widget="procurement.open_orders">
      <dl className="grid grid-cols-3 gap-3">
        <Stat label={t("widget.procurement.open_orders.count")} value={String(data.count)} />
        <Stat label={t("widget.procurement.open_orders.overdue")} value={String(data.overdue)} />
        <Stat label={t("quote.total.gross")} value={<MoneyText value={data.gross} />} />
      </dl>
      {data.items.length === 0 ? (
        <p className="text-sm text-fg-muted">{t("dashboard.no_data")}</p>
      ) : (
        <Table aria-label={t("widget.procurement.open_orders")}>
          <thead>
            <tr>
              <Th>{t("contract.field.document_no")}</Th>
              <Th>{t("quote.field.party")}</Th>
              <Th>{t("order.field.delivery_due")}</Th>
            </tr>
          </thead>
          <tbody>
            {data.items.map(({ order, overdue }) => (
              <Tr key={order.id}>
                <Td>
                  <Link to={`/procurement/orders/${order.id}`} className="text-brand hover:underline">
                    {order.number_series ?? "—"}
                  </Link>
                </Td>
                <Td>{parties.name(order.party_id) ?? "—"}</Td>
                <Td>
                  {order.delivery_due ? <DateText value={order.delivery_due} /> : "—"}
                  {overdue && (
                    <span className="ml-2">
                      <Badge tone="danger">{t("order.overdue")}</Badge>
                    </span>
                  )}
                </Td>
              </Tr>
            ))}
          </tbody>
        </Table>
      )}
    </div>
  );
}
