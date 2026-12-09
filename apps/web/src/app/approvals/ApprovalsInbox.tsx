import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, Inbox, Undo2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { ApiError, api, call, idempotencyKey, type Schemas } from "@/api/client";
import { usePendingApprovals, useShell } from "@/api/hooks";
import {
  Button,
  DateText,
  Dialog,
  DialogClose,
  EmptyState,
  MoneyText,
  Skeleton,
  Table,
  Td,
  Textarea,
  Th,
  Tr,
  useToast,
} from "@/design";
import { useI18n } from "@/i18n";

type Doc = Schemas["DocumentOut"];
type Decision = "approve" | "return";

/** Approve (note optional) or return (reason required) one document from the inbox. */
function DecisionDialog({ doc, decision, onClose }: { doc: Doc; decision: Decision; onClose: () => void }) {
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
  const { t, tx } = useI18n();
  const pending = usePendingApprovals();
  const shell = useShell(true);
  const [deciding, setDeciding] = useState<{ doc: Doc; decision: Decision } | null>(null);
  const types = new Map((shell.data?.document_types ?? []).map((d) => [d.code, d]));

  return (
    <div className="space-y-4 p-6">
      <h1 className="text-xl font-semibold text-fg">{t("approvals.title")}</h1>
      {pending.isPending ? (
        <Skeleton className="h-40 w-full" />
      ) : pending.error ? (
        <EmptyState title={t("list.error")} action={<Button onClick={() => void pending.refetch()}>{t("list.retry")}</Button>} />
      ) : pending.data.length === 0 ? (
        <EmptyState icon={<Inbox className="size-8" aria-hidden />} title={t("approvals.empty")} body={t("approvals.empty.body")} />
      ) : (
        <Table aria-label={t("approvals.title")}>
          <thead>
            <tr>
              <Th>{t("approvals.type")}</Th>
              <Th>{t("approvals.submitted_at")}</Th>
              <Th numeric>{t("doc.amount")}</Th>
              <Th>{t("doc.steps")}</Th>
              <Th>
                <span className="sr-only">{t("doc.actions")}</span>
              </Th>
            </tr>
          </thead>
          <tbody>
            {pending.data.map((doc) => {
              const type = types.get(doc.doc_type);
              const href = type?.web_path ? type.web_path.replace("{entity_id}", doc.entity_id) : null;
              const step = doc.steps[0];
              return (
                <Tr key={doc.id}>
                  <Td>
                    {href ? (
                      <Link to={href} className="font-medium text-brand hover:underline">
                        {type ? tx(type.label_key) : doc.doc_type}
                      </Link>
                    ) : (
                      (type && tx(type.label_key)) ?? doc.doc_type
                    )}
                  </Td>
                  <Td>
                    <DateText value={doc.submitted_at} />
                  </Td>
                  <Td numeric>
                    <MoneyText value={doc.amount ?? null} />
                  </Td>
                  <Td>{step ? t("doc.step", { n: step.sequence }) : "—"}</Td>
                  <Td className="text-right whitespace-nowrap">
                    <div className="inline-flex gap-2">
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
                  </Td>
                </Tr>
              );
            })}
          </tbody>
        </Table>
      )}
      {deciding && <DecisionDialog doc={deciding.doc} decision={deciding.decision} onClose={() => setDeciding(null)} />}
    </div>
  );
}
