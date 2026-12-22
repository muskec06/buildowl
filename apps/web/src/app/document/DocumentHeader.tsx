import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRef, type ReactNode } from "react";

import { ApiError, api, call, idempotencyKey, type Schemas } from "@/api/client";
import { DocumentHeaderView, useToast, type DocumentAction } from "@/design";
import { useI18n } from "@/i18n";

import { PrintButton } from "./PrintButton";

export type DocumentOut = Schemas["DocumentOut"];

/** Module-served actions (the module knows the body): edit, submit, correct. */
export interface ModuleActions {
  onEdit?: () => void;
  onSubmit?: (idempotencyKey: string) => Promise<DocumentOut>;
  onCorrect?: (reason: string, idempotencyKey: string) => Promise<unknown>;
  /** Correction has its own page (reason + changes): the button navigates instead of asking. */
  onCorrectPage?: () => void;
}

/** `party`: who the document is addressed to; `role`: what they sign as. */
export interface Printout {
  heading: string;
  partyId: string;
  role: string;
  content: ReactNode;
}

/**
 * Document header wired to the shared endpoints: approve / return / cancel go to
 * /api/v1/documents/{id}; edit / submit / correct are delegated to the module.
 * One Idempotency-Key per attempted action, reused if the same action is retried (D-077).
 */
export function DocumentHeader({
  title,
  document,
  onChanged,
  amountless = false,
  printout,
  ...module
}: {
  title: string;
  document: DocumentOut;
  onChanged?: (doc: DocumentOut) => void;
  /** The document type carries no amount (e.g. purchase request): no amount line. */
  amountless?: boolean;
  /** Paper copy: the other side of the document and its content. */
  printout?: Printout;
} & ModuleActions) {
  const { t, tx } = useI18n();
  const toast = useToast();
  const client = useQueryClient();
  const keys = useRef(new Map<string, string>());

  const run = useMutation({
    mutationFn: async ({ action, text }: { action: DocumentAction; text?: string }) => {
      const slot = `${action}:${document.updated_at}`;
      const key = keys.current.get(slot) ?? idempotencyKey();
      keys.current.set(slot, key);
      const path = { params: { path: { document_id: document.id } }, headers: { "Idempotency-Key": key } };
      switch (action) {
        case "approve":
          return call(api.POST("/api/v1/documents/{document_id}/approve", { ...path, body: { note: text ?? null } }));
        case "return":
          return call(api.POST("/api/v1/documents/{document_id}/return", { ...path, body: { reason: text ?? "" } }));
        case "cancel":
          return call(api.POST("/api/v1/documents/{document_id}/cancel", { ...path, body: { reason: text ?? "" } }));
        case "submit":
          return module.onSubmit?.(key);
        case "correct":
          return module.onCorrect?.(text ?? "", key);
        default:
          return undefined;
      }
    },
    onSuccess: (result, { action }) => {
      keys.current.clear();
      toast({ tone: "success", title: t(`doc.done.${action}` as "doc.done.approve") });
      void client.invalidateQueries({ queryKey: ["document", document.id] });
      void client.invalidateQueries({ queryKey: ["notifications"] });
      if (result && typeof result === "object" && "doc_type" in result) onChanged?.(result as DocumentOut);
    },
  });

  const allowed = document.actions.filter(
    (a) =>
      (a !== "edit" || module.onEdit) && (a !== "submit" || module.onSubmit) && (a !== "correct" || module.onCorrect || module.onCorrectPage),
  );
  const error = run.error ? tx(`error.${run.error instanceof ApiError ? run.error.code : "network"}`) : null;

  return (
    <DocumentHeaderView
      title={title}
      document={{
        ...document,
        // No amount at all is not the same as one the reader may not see.
        amount: amountless || (document.amount == null && !document.amount_hidden) ? undefined : document.amount,
        status: document.status as "draft" | "pending" | "approved" | "cancelled",
        actions: allowed,
      }}
      direct={module.onCorrectPage ? ["correct"] : []}
      tools={printout && <PrintButton document={document} printout={printout} />}
      busy={run.isPending ? run.variables.action : null}
      error={error}
      onAction={(action, text) => {
        if (action === "edit") return module.onEdit?.();
        if (action === "correct" && module.onCorrectPage) return module.onCorrectPage();
        run.reset();
        return run.mutateAsync({ action, text }).then(
          () => true,
          () => false,
        );
      }}
    />
  );
}
