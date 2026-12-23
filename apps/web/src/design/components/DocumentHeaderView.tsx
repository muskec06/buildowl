import { Check, CircleDashed, Pencil, RotateCcw, Send, Undo2, X, XCircle } from "lucide-react";
import { useState, type ReactNode } from "react";

import { useI18n, type MessageKey } from "@/i18n";

import { cn } from "../cn";
import { StatusBadge } from "./Badge";
import { Button } from "./Button";
import { Textarea } from "./Field";
import { Dialog, DialogClose } from "./Overlays";
import { usePageTitle } from "./PageTitle";
import { DateText, MoneyText } from "./Values";

export type DocumentAction = "edit" | "submit" | "approve" | "return" | "cancel" | "correct";

export interface HeaderStep {
  sequence: number;
  status: string;
  decided_at?: string | null;
  note?: string | null;
  /** The approver a deputy decided for. */
  on_behalf_of_name?: string | null;
}

export interface HeaderDocument {
  number?: string | null;
  status: "draft" | "pending" | "approved" | "cancelled";
  status_note?: string | null;
  amount?: string | null;
  steps: HeaderStep[];
  /** The reader is a deputy: whom they decide for. */
  acting_for?: string | null;
  actions: string[];
}

/** Actions that need a text: reason required for return/cancel/correct, note optional for approve. */
const TEXT: Partial<Record<DocumentAction, { required: boolean }>> = {
  approve: { required: false },
  return: { required: true },
  cancel: { required: true },
  correct: { required: true },
};

const ICON: Record<DocumentAction, ReactNode> = {
  edit: <Pencil className="size-4" aria-hidden />,
  submit: <Send className="size-4" aria-hidden />,
  approve: <Check className="size-4" aria-hidden />,
  return: <Undo2 className="size-4" aria-hidden />,
  cancel: <XCircle className="size-4" aria-hidden />,
  correct: <RotateCcw className="size-4" aria-hidden />,
};

const ORDER: DocumentAction[] = ["edit", "submit", "approve", "return", "correct", "cancel"];

function StepIcon({ status }: { status: string }) {
  if (status === "approved") return <Check className="size-3.5 text-success" aria-hidden />;
  if (status === "rejected") return <X className="size-3.5 text-danger" aria-hidden />;
  return <CircleDashed className="size-3.5 text-fg-muted" aria-hidden />;
}

/**
 * Document header: number, status, approval steps, amount and the actions the server allows
 * (`actions` from /documents, D-091). `onAction` performs it; a text is asked first where needed.
 */
export function DocumentHeaderView({
  title,
  document,
  onAction,
  busy,
  error,
  headingLevel = 1,
  direct = [],
  tools,
}: {
  /** Buttons that do not change the document (print), after the actions. */
  tools?: ReactNode;
  /** Actions performed without the text dialog (e.g. correct opens the module's own page). */
  direct?: DocumentAction[];
  headingLevel?: 1 | 2;
  title: string;
  document: HeaderDocument;
  /** Resolve to `false` when the action failed: the dialog then stays open with the error. */
  onAction: (action: DocumentAction, text?: string) => void | boolean | Promise<boolean | void>;
  busy?: DocumentAction | null;
  error?: string | null;
}) {
  const { t } = useI18n();
  const [asking, setAsking] = useState<DocumentAction | null>(null);
  const [text, setText] = useState("");
  const Heading = headingLevel === 1 ? "h1" : "h2";
  usePageTitle(headingLevel === 1 ? [document.number, title].filter(Boolean).join(" · ") : null);
  const available = ORDER.filter((a) => document.actions.includes(a));

  function start(action: DocumentAction) {
    if (TEXT[action] && !direct.includes(action)) {
      setText("");
      setAsking(action);
    } else void onAction(action);
  }

  async function confirm() {
    if (!asking) return;
    const ok = await onAction(asking, text.trim() || undefined);
    if (ok !== false) setAsking(null);
  }

  return (
    <header className="space-y-3">
      <div className="flex flex-wrap items-start gap-3">
        <div className="min-w-0 flex-1">
          <p className="text-xs text-fg-muted">{title}</p>
          <Heading className="flex items-center gap-2 text-xl font-semibold text-fg">
            <span>{document.number ?? t("doc.number.pending")}</span>
            <StatusBadge status={document.status} />
          </Heading>
        </div>
        {document.amount !== undefined && (
          <div className="text-right">
            <p className="text-xs text-fg-muted">{t("doc.amount")}</p>
            <p className="text-lg font-semibold">
              <MoneyText value={document.amount} />
            </p>
          </div>
        )}
      </div>

      {document.status_note && (
        <p className={cn("rounded-md px-3 py-2 text-sm", document.status === "draft" ? "bg-warning-soft text-fg" : "bg-muted text-fg-muted")}>
          {t(document.status === "draft" ? "doc.returned_reason" : "doc.status_note")}: {document.status_note}
        </p>
      )}

      {document.steps.length > 0 && (
        <ol aria-label={t("doc.steps")} className="flex flex-wrap items-center gap-2 text-xs">
          {document.steps.map((s) => (
            <li key={s.sequence} className="flex items-center gap-1 rounded-full border border-border px-2 py-0.5 text-fg">
              <StepIcon status={s.status} />
              <span>{t("doc.step", { n: s.sequence })}</span>
              <span className="text-fg-muted">· {t(`doc.step.${s.status}` as MessageKey)}</span>
              {s.decided_at && (
                <span className="text-fg-muted">
                  · <DateText value={s.decided_at} />
                </span>
              )}
              {s.on_behalf_of_name && <span className="text-fg-muted">· {t("delegation.for", { name: s.on_behalf_of_name })}</span>}
              {s.note && <span className="break-words text-fg-muted">· {s.note}</span>}
            </li>
          ))}
        </ol>
      )}

      {document.acting_for && <p className="text-sm text-fg-muted">{t("delegation.acting", { name: document.acting_for })}</p>}

      {(available.length > 0 || tools) && (
        <div className="flex flex-wrap gap-2" role="toolbar" aria-label={t("doc.actions")}>
          {available.map((a) => (
            <Button
              key={a}
              size="sm"
              variant={a === "approve" || a === "submit" ? "primary" : a === "cancel" ? "ghost" : "secondary"}
              icon={ICON[a]}
              loading={busy === a}
              disabled={Boolean(busy) && busy !== a}
              onClick={() => start(a)}
            >
              {t(`doc.action.${a}`)}
            </Button>
          ))}
          {tools}
        </div>
      )}
      {error && !asking && (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      )}

      <Dialog
        open={asking !== null}
        onOpenChange={(o) => !o && setAsking(null)}
        title={asking ? t(`doc.action.${asking}`) : ""}
        description={asking ? t(`doc.confirm.${asking}` as MessageKey) : undefined}
        footer={
          <>
            <DialogClose asChild>
              <Button variant="ghost">{t("common.cancel")}</Button>
            </DialogClose>
            <Button
              variant={asking === "cancel" ? "danger" : "primary"}
              loading={busy === asking}
              disabled={Boolean(asking && TEXT[asking]?.required && !text.trim())}
              onClick={() => void confirm()}
            >
              {asking ? t(`doc.action.${asking}`) : ""}
            </Button>
          </>
        }
      >
        <label className="flex flex-col gap-1.5 text-sm font-medium text-fg">
          {asking && TEXT[asking]?.required ? t("doc.reason") : t("doc.note")}
          <Textarea value={text} maxLength={2000} onChange={(e) => setText(e.target.value)} />
        </label>
        {error && (
          <p role="alert" className="mt-2 text-sm text-danger">
            {error}
          </p>
        )}
      </Dialog>
    </header>
  );
}
