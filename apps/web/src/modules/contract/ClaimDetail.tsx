import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router";

import { ApiError, api, call } from "@/api/client";
import { DocumentPage } from "@/app/document/DocumentPage";
import { DocumentHeader } from "@/app/document/DocumentHeader";
import { useParties } from "@/app/reference";
import { DateText, EmptyState, Skeleton, formatDate } from "@/design";
import { useI18n } from "@/i18n";

import { ClaimBreakdown, ClaimPrint, Warnings } from "./claimParts";

export function ClaimDetail() {
  const { claimId = "" } = useParams();
  const { t, locale } = useI18n();
  const navigate = useNavigate();
  const client = useQueryClient();
  const parties = useParties();
  const detail = useQuery({
    queryKey: ["document-owner", "claim", claimId],
    queryFn: () => call(api.GET("/api/v1/contract/claims/{claim_id}", { params: { path: { claim_id: claimId } } })),
  });
  const contractId = detail.data?.claim.contract_id ?? "";
  const contract = useQuery({
    queryKey: ["document-owner", "contract", contractId],
    queryFn: () => call(api.GET("/api/v1/contract/contracts/{contract_id}", { params: { path: { contract_id: contractId } } })),
    enabled: Boolean(contractId),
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
  const { claim, document, warnings } = detail.data;
  const c = contract.data?.contract;
  const title = [t("contract.doc.claim"), c?.number, c && parties.name(c.party_id), formatDate(claim.period_end, locale)]
    .filter(Boolean)
    .join(" — ");
  const refresh = () => client.invalidateQueries({ queryKey: ["document-owner"] });

  return (
    <DocumentPage document={document}>
      <Link to={`/contract/${claim.contract_id}`} className="inline-flex items-center gap-1 text-sm text-brand hover:underline">
        <ArrowLeft className="size-4" aria-hidden />
        {c ? `${t("contract.doc.contract")} ${c.number}` : t("contract.doc.contract")}
      </Link>
      <DocumentHeader
        title={title}
        document={document}
        onChanged={() => void refresh()}
        printout={{
          heading: t("contract.doc.claim"),
          partyId: claim.party_id,
          role: t("print.role.contractor"),
          content: <ClaimPrint claim={claim} contract={c} />,
        }}
        onEdit={() => navigate(`/contract/claims/${claimId}/edit`)}
        onCorrectPage={() => navigate(`/contract/claims/${claimId}/correct`)}
        onSubmit={(key) =>
          call(
            api.POST("/api/v1/contract/claims/{claim_id}/submit", {
              params: { path: { claim_id: claimId } },
              headers: { "Idempotency-Key": key },
            }),
          )
        }
      />
      <Warnings codes={warnings} />
      <dl className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
        <div>
          <dt className="text-xs text-fg-muted">{t("claim.field.period_end")}</dt>
          <dd className="font-semibold text-fg">
            <DateText value={claim.period_end} />
          </dd>
        </div>
        <div>
          <dt className="text-xs text-fg-muted">{t("claim.field.claim_no")}</dt>
          <dd className="font-semibold text-fg">{claim.claim_no ?? "—"}</dd>
        </div>
        <div className="col-span-2">
          <dt className="text-xs text-fg-muted">{t("claim.field.note")}</dt>
          <dd className="text-fg">{claim.note ?? "—"}</dd>
        </div>
      </dl>
      <div className="max-w-xl">
        <ClaimBreakdown title={t("claim.calc.title")} calc={claim} />
      </div>
    </DocumentPage>
  );
}
