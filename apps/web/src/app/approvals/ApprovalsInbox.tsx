import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, Inbox, Undo2, UserCheck } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router";

import { ApiError, api, call, idempotencyKey, type Schemas } from "@/api/client";
import { usePendingApprovals, useShell } from "@/api/hooks";
import {
  Button,
  Dialog,
  DialogClose,
  EmptyState,
  MoneyText,
  Skeleton,
  Textarea,
  formatDate,
  formatDateTime,
  useToast,
  PageTitle,
} from "@/design";
import { useI18n } from "@/i18n";

type Doc = Schemas["DocumentOut"];
type Decision = "approve" | "return";

/** Approve (note optional) or return (reason required) one document from the inbox. */
function DecisionDialog({ doc, name, decision, onClose }: { doc: Doc; name: string; decision: Decision; onClose: () => void }) {
  const { t, tx } = useI18n();
  const toast = useToast();
  const client = useQueryClient();
  const [text, setText] = useState("");
  const [key] = useState(idempotencyKey);
  const run = useMutation({
    mutationFn: () => {
      const init = { params: { path: { document_id: doc.id } }, headers: { "Idempotency-Key": key } };
      return decision === "approve"
        ? call(api.POST("/api/v1/documents/{document_id}/approve", { ...init, body: { note: text.trim() || null } }))
        : call(api.POST("/api/v1/documents/{document_id}/return", { ...init, body: { reason: text.trim() } }));
    },
    onSuccess: () => {
      toast({ tone: "success", title: t(decision === "approve" ? "doc.done.approve" : "doc.done.return") });
      void client.invalidateQueries({ queryKey: ["approvals"] });
      void client.invalidateQueries({ queryKey: ["document-owner"] });
      void client.invalidateQueries({ queryKey: ["contract"] });
      onClose();
    },
  });
  const label = t(decision === "approve" ? "doc.action.approve" : "doc.action.return");
  return (
    <Dialog
      open
      onOpenChange={(o) => !o && onClose()}
      title={label}
      description={t(decision === "approve" ? "doc.confirm.approve" : "doc.confirm.return")}
      footer={
        <>
          <DialogClose asChild>
            <Button variant="ghost">{t("common.cancel")}</Button>
          </DialogClose>
          <Button loading={run.isPending} disabled={decision === "return" && !text.trim()} onClick={() => run.mutate()}>
            {label}
          </Button>
        </>
      }
    >
      <p className="mb-3 text-sm font-medium text-fg">
        {name}
        {doc.amount != null && (
          <>
            {" · "}
            <MoneyText value={doc.amount} />
          </>
        )}
      </p>
      <label className="flex flex-col gap-1.5 text-sm font-medium text-fg">
        {decision === "return" ? t("doc.reason") : t("doc.note")}
        <Textarea value={text} maxLength={2000} onChange={(e) => setText(e.target.value)} />
      </label>
      {run.error && (
        <p role="alert" className="mt-2 text-sm text-danger">
          {tx(`error.${run.error instanceof ApiError ? run.error.code : "network"}`)}
        </p>
      )}
    </Dialog>
  );
}

/** "Onayımı bekleyenler": every document whose current step the user may decide. */
export function ApprovalsInbox() {
  const { t, tx, locale } = useI18n();
  const pending = usePendingApprovals();
  const navigate = useNavigate();
  const shell = useShell(true);
  const [deciding, setDeciding] = useState<{ doc: Doc; decision: Decision } | null>(null);
  const types = new Map((shell.data?.document_types ?? []).map((d) => [d.code, d]));
  const projects = shell.data?.projects ?? [];
  /** What is being approved: "Hakediş — Örnek Firma — 30.11.2026". */
  const heading = (doc: Doc) => {
    const type = types.get(doc.doc_type);
    const about = doc.summary;
    return [type ? tx(type.label_key) : doc.doc_type, about?.party ?? about?.subject, about?.date && formatDate(about.date, locale)]
      .filter(Boolean)
      .join(" — ");
  };

  return (
    <div className="space-y-4 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <PageTitle>{t("approvals.title")}</PageTitle>
        <Button variant="secondary" icon={<UserCheck className="size-4" aria-hidden />} onClick={() => navigate("/approvals/deputies")}>
          {t("delegation.open")}
        </Button>
      </div>
      {pending.isPending ? (
        <Skeleton className="h-40 w-full" />
      ) : pending.error ? (
        <EmptyState title={t("list.error")} action={<Button onClick={() => void pending.refetch()}>{t("list.retry")}</Button>} />
      ) : pending.data.length === 0 ? (
        <EmptyState icon={<Inbox className="size-8" aria-hidden />} title={t("approvals.empty")} body={t("approvals.empty.body")} />
      ) : (
        <ul aria-label={t("approvals.title")} className="divide-y divide-border rounded-lg border border-border bg-surface">
          {pending.data.map((doc) => {
            const path = types.get(doc.doc_type)?.web_path;
            const name = heading(doc);
            const step = doc.steps[0];
            return (
              <li key={doc.id} className="flex flex-wrap items-center gap-x-6 gap-y-3 p-4">
                <div className="min-w-0 flex-1 basis-72 space-y-1">
                  <p className="font-medium">
                    {path ? (
                      <Link to={path.replace("{entity_id}", doc.entity_id)} className="text-brand hover:underline">
                        {name}
                      </Link>
                    ) : (
                      name
                    )}
                  </p>
                  {doc.summary?.subject && doc.summary.party && <p className="text-sm break-words text-fg">{doc.summary.subject}</p>}
                  <p className="text-xs text-fg-muted">
                    {[
                      doc.number,
                      projects.find((p) => p.id === doc.project_id)?.name,
                      doc.submitted_at && t("approvals.waiting", { time: formatDateTime(doc.submitted_at, locale) }),
                      step && t("doc.step", { n: step.sequence }),
                      doc.acting_for && t("delegation.for", { name: doc.acting_for }),
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                  </p>
                </div>
                {(doc.amount != null || doc.amount_hidden) && (
                  <p className="font-semibold text-fg">
                    <MoneyText value={doc.amount ?? null} />
                  </p>
                )}
                <div className="flex gap-2">
                  <Button size="sm" icon={<Check className="size-4" aria-hidden />} onClick={() => setDeciding({ doc, decision: "approve" })}>
                    {t("doc.action.approve")}
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    icon={<Undo2 className="size-4" aria-hidden />}
                    onClick={() => setDeciding({ doc, decision: "return" })}
                  >
                    {t("doc.action.return")}
                  </Button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
      {deciding && <DecisionDialog doc={deciding.doc} name={heading(deciding.doc)} decision={deciding.decision} onClose={() => setDeciding(null)} />}
    </div>
  );
}
