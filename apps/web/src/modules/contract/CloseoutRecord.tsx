import { useQuery } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import { Link, useParams } from "react-router";

import { ApiError, api, call } from "@/api/client";
import { ContextPanel } from "@/app/ContextPanel";
import { DocumentHeader } from "@/app/document/DocumentHeader";
import { useParties } from "@/app/reference";
import { Card, DateText, EmptyState, MoneyText, Skeleton, Stat } from "@/design";
import { useI18n } from "@/i18n";

import { FinalAccountFigures, useRefreshCloseout } from "./closeout";

/** One extra work order / retention release / final account (approval inbox link target).
 * Drafts are not edited: cancel and create a new one (D-127). */
export function CloseoutRecord() {
  const { entityId = "" } = useParams();
  const { t } = useI18n();
  const parties = useParties();
  const refresh = useRefreshCloseout();
  const detail = useQuery({
    queryKey: ["contract", "closeout-record", entityId],
    queryFn: () => call(api.GET("/api/v1/contract/closeout-records/{entity_id}", { params: { path: { entity_id: entityId } } })),
  });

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
  const { record, document } = detail.data;
  const label = t(record.kind === "contract.extra_work" ? "contract.doc.extra_work" : record.kind === "contract.retention_release" ? "contract.doc.retention_release" : "contract.doc.final_account");
  const title = [label, `${t("contract.doc.contract")} ${record.contract_number}`, parties.name(record.party_id)].filter(Boolean).join(" — ");
  const submit = (key: string) => {
    const headers = { "Idempotency-Key": key };
    if (record.extra_work) return call(api.POST("/api/v1/contract/extra-works/{extra_id}/submit", { params: { path: { extra_id: entityId } }, headers }));
    if (record.release) return call(api.POST("/api/v1/contract/retention-releases/{release_id}/submit", { params: { path: { release_id: entityId } }, headers }));
    return call(api.POST("/api/v1/contract/final-accounts/{account_id}/submit", { params: { path: { account_id: entityId } }, headers }));
  };
  const { extra_work: extra, release, final_account: account } = record;

  return (
    <div className="flex min-h-full">
      <div className="min-w-0 flex-1 space-y-4 p-6">
        <Link to={`/contract/${record.contract_id}`} className="inline-flex items-center gap-1 text-sm text-brand hover:underline">
          <ArrowLeft className="size-4" aria-hidden />
          {t("contract.doc.contract")} {record.contract_number}
        </Link>
        <DocumentHeader title={title} document={document} onChanged={() => void refresh()} onSubmit={submit} />
        {extra && (
          <Card>
            <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              <Stat label={t("contract.extra.order_date")} value={<DateText value={extra.order_date} />} />
              <Stat label={t("contract.closeout.amount")} value={<MoneyText value={extra.amount} />} />
            </dl>
            <p className="mt-3 text-sm whitespace-pre-wrap text-fg">{extra.description}</p>
          </Card>
        )}
        {release && (
          <Card>
            <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              <Stat label={t("contract.release.release_date")} value={<DateText value={release.release_date} />} />
              <Stat label={t("contract.closeout.amount")} value={<MoneyText value={release.amount} />} />
            </dl>
            {release.note && <p className="mt-3 text-sm whitespace-pre-wrap text-fg">{release.note}</p>}
          </Card>
        )}
        {account && (
          <Card title={t("contract.final.account_date")} actions={<DateText value={account.account_date} />}>
            <FinalAccountFigures account={account} />
            {document.status === "draft" && <p className="mt-3 text-sm text-fg-muted">{t("contract.final.recomputed")}</p>}
            {account.note && <p className="mt-3 text-sm whitespace-pre-wrap text-fg">{account.note}</p>}
          </Card>
        )}
      </div>
      <ContextPanel documentId={document.id} />
    </div>
  );
}
