import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createColumnHelper } from "@tanstack/react-table";
import { ArrowLeft, Plus } from "lucide-react";
import { useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { ApiError, api, call, type Schemas } from "@/api/client";
import { ContextPanel } from "@/app/ContextPanel";
import { Slot } from "@/app/slots";
import { DocumentHeader } from "@/app/document/DocumentHeader";
import { useCursorList } from "@/app/list/views";
import { useProject } from "@/app/project";
import { useCostCodes, useParties } from "@/app/reference";
import {
  Badge,
  Button,
  Card,
  DataTable,
  DateText,
  EmptyState,
  MoneyText,
  PercentText,
  Skeleton,
  StatusBadge,
  emptyViewState,
  type Tone,
} from "@/design";
import { useI18n, type MessageKey } from "@/i18n";

import { CloseoutSection, useCloseout } from "./closeout";

type Claim = Schemas["ClaimOut"];
type Summary = Schemas["ContractSummaryOut"];
type Status = "draft" | "pending" | "approved" | "cancelled";
type MoneyKey = { [K in keyof Summary]: Summary[K] extends string | null ? K : never }[keyof Summary];

/** Summary figures shown on the contract page, in Excel's column order. */
const FIGURES: MoneyKey[] = [
  "current_amount",
  "total_gross",
  "remaining",
  "total_payable",
  "claim_payments",
  "remaining_debt",
  "advance_paid",
  "remaining_advance",
  "barter_deducted",
  "remaining_barter",
];

const DURATION_TONE: Record<string, Tone> = { ongoing: "brand", completed: "success", overdue: "danger" };

function Figure({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="truncate text-xs text-fg-muted">{label}</dt>
      <dd className="text-base font-semibold text-fg">{children}</dd>
    </div>
  );
}

function SummaryCard({ summary }: { summary: Summary }) {
  const { t } = useI18n();
  return (
    <Card title={t("contract.summary")}>
      <div className="mb-3 flex flex-wrap gap-2">
        {summary.duration_status && (
          <Badge tone={DURATION_TONE[summary.duration_status]}>{t(`contract.duration.${summary.duration_status}` as MessageKey)}</Badge>
        )}
        {summary.warnings.map((w) => (
          <Badge key={w} tone="warning">
            {t(`contract.warning.${w}` as MessageKey)}
          </Badge>
        ))}
      </div>
      <dl className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
        <Figure label={t("contract.summary.completion")}>
          <PercentText value={summary.completion} />
        </Figure>
        {FIGURES.map((key) => (
          <Figure key={key} label={t(`contract.summary.${key}` as MessageKey)}>
            <MoneyText value={summary[key] as string | null} />
          </Figure>
        ))}
      </dl>
    </Card>
  );
}

function ClaimsTable({ contractId }: { contractId: string }) {
  const { t } = useI18n();
  const navigate = useNavigate();
  const [state, setState] = useState(emptyViewState);
  const list = useCursorList(["contract", "claims", contractId], (cursor) =>
    call(api.GET("/api/v1/contract/claims", { params: { query: { contract_id: contractId, cursor, limit: 100 } } })),
  );
  const columns = useMemo(() => {
    const c = createColumnHelper<Claim>();
    const money = (key: "gross" | "total_deductions" | "payable") =>
      c.accessor(key, {
        header: t(`claim.field.${key}`),
        meta: { label: t(`claim.field.${key}`), numeric: true, decimal: true },
        cell: (v) => <MoneyText value={v.getValue()} />,
      });
    return [
      c.accessor("period_end", {
        header: t("claim.field.period_end"),
        meta: { label: t("claim.field.period_end") },
        cell: (v) => <DateText value={v.getValue()} />,
      }),
      c.accessor("claim_no", { header: t("claim.field.claim_no"), meta: { label: t("claim.field.claim_no") }, cell: (v) => v.getValue() ?? "—" }),
      c.accessor("number_series", {
        header: t("contract.field.document_no"),
        meta: { label: t("contract.field.document_no") },
        cell: (v) => v.getValue() ?? "—",
      }),
      money("gross"),
      money("total_deductions"),
      money("payable"),
      c.accessor("status", {
        header: t("contract.field.status"),
        meta: { label: t("contract.field.status") },
        cell: (v) => <StatusBadge status={v.getValue() as Status} />,
      }),
    ];
  }, [t]);
  return (
    <DataTable
      label={t("claim.list.title")}
      columns={columns}
      data={list.rows}
      getRowId={(r) => r.id}
      state={state}
      onStateChange={setState}
      loading={list.loading}
      error={list.error ? t("list.error") : undefined}
      onRetry={list.retry}
      hasMore={list.hasMore}
      loadingMore={list.loadingMore}
      onLoadMore={list.onLoadMore}
      empty={{ title: t("claim.list.empty") }}
      onRowOpen={(r) => navigate(`/contract/claims/${r.id}`)}
    />
  );
}

export function ContractDetail() {
  const { id = "" } = useParams();
  const { t } = useI18n();
  const client = useQueryClient();
  const navigate = useNavigate();
  const { can } = useProject();
  const parties = useParties();
  const units = useCostCodes();
  const detail = useQuery({
    queryKey: ["document-owner", "contract", id],
    queryFn: () => call(api.GET("/api/v1/contract/contracts/{contract_id}", { params: { path: { contract_id: id } } })),
  });
  const closeout = useCloseout(id, detail.data?.contract.status === "approved");
  const frozen = Boolean(closeout.data?.final_account); // a live final account takes no claims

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
  const { contract, document, summary } = detail.data;
  const refresh = () => client.invalidateQueries({ queryKey: ["document-owner", "contract", id] });
  const title = [t("contract.doc.contract"), contract.number, parties.name(contract.party_id)].filter(Boolean).join(" — ");

  return (
    <div className="flex min-h-full">
      <div className="min-w-0 flex-1 space-y-4 p-6">
        <Link to="/contract" className="inline-flex items-center gap-1 text-sm text-brand hover:underline">
          <ArrowLeft className="size-4" aria-hidden />
          {t("contract.list.title")}
        </Link>
        <DocumentHeader
          title={title}
          document={document}
          onChanged={() => void refresh()}
          onEdit={() => navigate(`/contract/${id}/edit`)}
          onCorrectPage={() => navigate(`/contract/${id}/correct`)}
          onSubmit={(key) =>
            call(
              api.POST("/api/v1/contract/contracts/{contract_id}/submit", {
                params: { path: { contract_id: id } },
                headers: { "Idempotency-Key": key },
              }),
            )
          }
        />
        <dl className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
          <Figure label={t("contract.field.unit")}>{units.name(contract.unit_id) ?? "—"}</Figure>
          <Figure label={t("contract.field.contract_date")}>
            <DateText value={contract.contract_date} />
          </Figure>
          <Figure label={t("contract.field.site_handover_date")}>
            <DateText value={contract.site_handover_date} />
          </Figure>
          <Figure label={t("contract.field.end_date")}>
            <DateText value={contract.end_date} />
          </Figure>
        </dl>
        <SummaryCard summary={summary} />
        <section className="space-y-2">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-base font-semibold text-fg">{t("claim.list.title")}</h2>
            {contract.status !== "cancelled" && !frozen && can("contract.claim.write") && (
              <Button size="sm" icon={<Plus className="size-4" aria-hidden />} onClick={() => navigate(`/contract/${id}/claims/new`)}>
                {t("claim.new")}
              </Button>
            )}
          </div>
          <ClaimsTable contractId={id} />
        </section>
        <CloseoutSection contractId={id} contractStatus={contract.status} />
        <Slot name="contract.detail" entityId={id} projectId={contract.project_id} />
      </div>
      <ContextPanel documentId={document.id} />
    </div>
  );
}
