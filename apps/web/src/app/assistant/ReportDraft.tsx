import { ClipboardCopy, FileDown, TriangleAlert } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { ApiError } from "@/api/client";
import { useAssistantReport, useAssistantUsage, type ReportDraft as Draft } from "@/api/hooks";
import { Badge, Button, Card, Checkbox, DateInput, EmptyState, Field, useToast } from "@/design";
import { useI18n } from "@/i18n";

import { useProject } from "../project";

/** Plain text of a draft (clipboard). */
// ASCII only: some browsers drop a non-ASCII download name and save the file as "download".
export function fileName(title: string): string {
  const ascii = title.replace(/ı/g, "i").replace(/İ/g, "I").normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  return ascii.replace(/[^A-Za-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60) || "report";
}

export function draftText(draft: Draft, summaryTitle: string): string {
  const parts = [draft.title];
  if (draft.summary) parts.push(`${summaryTitle}\n${draft.summary}`);
  for (const s of draft.sections) parts.push(`${s.title}\n${s.lines.join("\n")}`);
  return parts.join("\n\n");
}

const escape = (text: string) => text.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]!);

/** Word opens an HTML document saved as .doc; no extra library needed. */
function wordFile(draft: Draft, summaryTitle: string): Blob {
  const body = [
    `<h1>${escape(draft.title)}</h1>`,
    draft.summary ? `<h2>${escape(summaryTitle)}</h2><p>${escape(draft.summary)}</p>` : "",
    ...draft.sections.map((s) => `<h2>${escape(s.title)}</h2>${s.lines.map((l) => `<p>${escape(l)}</p>`).join("")}`),
  ].join("");
  const html = `<html><head><meta charset="utf-8"><title>${escape(draft.title)}</title></head><body>${body}</body></html>`;
  return new Blob(["﻿", html], { type: "application/msword" });
}

function monthStart(): string {
  const now = new Date();
  return new Date(Date.UTC(now.getFullYear(), now.getMonth(), 1)).toISOString().slice(0, 10);
}

/** Period report draft of the selected project (D-137): figures from the module tools, an
 *  optional assistant summary; copy or export to Word, nothing is saved. */
export function ReportDraft() {
  const { t, tx } = useI18n();
  const toast = useToast();
  const { current, can } = useProject();
  const usage = useAssistantUsage(can("assistant.use"));
  const summaryAllowed = !!usage.data?.enabled && usage.data.available;
  const build = useAssistantReport();
  const [from, setFrom] = useState(monthStart());
  const [to, setTo] = useState(new Date().toISOString().slice(0, 10));
  const [summary, setSummary] = useState(false);
  const draft = build.data;
  const error = build.error ? tx(`error.${build.error instanceof ApiError ? build.error.code : "network"}`) : null;

  const copy = async () => {
    if (!draft) return;
    await navigator.clipboard.writeText(draftText(draft, t("assistant.report.summary")));
    toast({ tone: "success", title: t("assistant.report.copied") });
  };
  const exportWord = () => {
    if (!draft) return;
    const url = URL.createObjectURL(wordFile(draft, t("assistant.report.summary")));
    const a = document.createElement("a");
    a.href = url;
    a.download = `${fileName(draft.title)}.doc`;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000); // after the download has started
  };

  return (
    <div className="space-y-4 p-4 sm:p-6">
      <h1 className="text-xl font-semibold text-fg">{t("assistant.report.page")}</h1>
      {!current ? (
        <EmptyState title={t("assistant.report.no_project")} />
      ) : (
        <Card>
          <form
            className="flex flex-wrap items-end gap-4"
            onSubmit={(event) => {
              event.preventDefault();
              build.mutate({ project_id: current.id, period_from: from, period_to: to, summary: summary && summaryAllowed });
            }}
          >
            <Field label={t("assistant.report.from")}>{(p) => <DateInput {...p} value={from} onValueChange={(v) => setFrom(v)} />}</Field>
            <Field label={t("assistant.report.to")}>{(p) => <DateInput {...p} value={to} onValueChange={(v) => setTo(v)} />}</Field>
            {summaryAllowed && (
              <Checkbox label={t("assistant.report.with_summary")} checked={summary} onChange={(e) => setSummary(e.target.checked)} />
            )}
            <Button type="submit" loading={build.isPending} disabled={!from || !to}>
              {t("assistant.report.create")}
            </Button>
          </form>
          {error && (
            <p role="alert" className="mt-3 text-sm text-danger">
              {error}
            </p>
          )}
        </Card>
      )}
      {current && !draft && !build.isPending && <EmptyState title={t("assistant.report.empty")} body={t("assistant.report.not_saved")} />}
      {draft && (
        <Card
          title={draft.title}
          actions={
            <div className="flex items-center gap-2">
              <Badge tone="warning">{t("assistant.report.draft")}</Badge>
              <Button variant="secondary" size="sm" icon={<ClipboardCopy className="size-4" aria-hidden />} onClick={() => void copy()}>
                {t("assistant.report.copy")}
              </Button>
              <Button variant="secondary" size="sm" icon={<FileDown className="size-4" aria-hidden />} onClick={exportWord}>
                {t("assistant.report.word")}
              </Button>
            </div>
          }
        >
          <article aria-label={t("assistant.report.draft")} className="space-y-4 text-sm text-fg">
            {draft.summary && (
              <section className="space-y-1">
                <h2 className="font-semibold">{t("assistant.report.summary")}</h2>
                <p>{draft.summary}</p>
                {draft.unverified.length > 0 && (
                  <Badge tone="warning">
                    <TriangleAlert className="size-3" aria-hidden />
                    {t("assistant.chat.unverified", { numbers: draft.unverified.join(", ") })}
                  </Badge>
                )}
              </section>
            )}
            {draft.sections.map((s) => (
              <section key={s.key} className="space-y-1">
                <h2 className="font-semibold">
                  <Link to={s.web_path} className="text-brand underline">
                    {s.title}
                  </Link>
                </h2>
                {s.lines.map((line, i) => (
                  <p key={i}>{line}</p>
                ))}
              </section>
            ))}
            <p className="text-xs text-fg-muted">{t("assistant.report.not_saved")}</p>
          </article>
        </Card>
      )}
    </div>
  );
}
