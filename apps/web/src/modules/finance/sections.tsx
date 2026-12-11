import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";

import { api, call } from "@/api/client";
import type { SectionProps } from "@/app/slots";
import { useParties } from "@/app/reference";
import { DateText, MoneyText, Skeleton, StatusBadge, Table, Td, Th, Tr } from "@/design";
import { useI18n } from "@/i18n";

type Status = "draft" | "pending" | "approved" | "cancelled";

/** Contract detail (slot "contract.detail"): payments with an allocation to this contract. */
export function ContractPayments({ entityId, projectId }: SectionProps) {
  const { t } = useI18n();
  const parties = useParties();
  const payments = useQuery({
    queryKey: ["finance", "payments", "contract", entityId],
    queryFn: () =>
      call(api.GET("/api/v1/finance/payments", { params: { query: { project_id: projectId, contract_id: entityId, limit: 100 } } })),
  });
  const rows = [...(payments.data?.items ?? [])].sort((a, b) => b.payment_date.localeCompare(a.payment_date));
  return (
    <section className="space-y-2" aria-labelledby="contract-payments">
      <h2 id="contract-payments" className="text-base font-semibold text-fg">
        {t("payment.list.title")}
      </h2>
      {payments.isPending ? (
        <Skeleton className="h-24 w-full" />
      ) : payments.isError ? (
        <p className="text-sm text-danger">{t("list.error")}</p>
      ) : rows.length === 0 ? (
        <p className="text-sm text-fg-muted">{t("payment.contract.empty")}</p>
      ) : (
        <Table aria-labelledby="contract-payments">
          <thead>
            <tr>
              <Th>{t("payment.field.payment_date")}</Th>
              <Th>{t("payment.field.party")}</Th>
              <Th>{t("payment.field.method")}</Th>
              <Th numeric>{t("payment.field.amount")}</Th>
              <Th>{t("contract.field.status")}</Th>
            </tr>
          </thead>
          <tbody>
            {rows.map((p) => (
              <Tr key={p.id}>
                <Td>
                  <Link to={`/finance/payments/${p.id}`} className="text-brand hover:underline">
                    <DateText value={p.payment_date} />
                  </Link>
                </Td>
                <Td>{parties.name(p.party_id) ?? "—"}</Td>
                <Td>{t(`payment.method.${p.method}`)}</Td>
                <Td numeric>
                  <MoneyText value={p.amount} />
                </Td>
                <Td>
                  <StatusBadge status={p.status as Status} />
                </Td>
              </Tr>
            ))}
          </tbody>
        </Table>
      )}
    </section>
  );
}
