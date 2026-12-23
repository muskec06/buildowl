import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState, type FormEvent } from "react";

import { ApiError, api, call, idempotencyKey, type Schemas } from "@/api/client";
import { Attachments } from "@/app/files/Attachments";
import { Button, DateText, EmptyState, Skeleton, Tabs, Textarea } from "@/design";
import { useI18n } from "@/i18n";

type History = Schemas["HistoryOut"];

/** Rows a reader understands: no technical rows, and one line for edits saved minutes apart. */
function readable(rows: History[]): History[] {
  const minute = (h: History) => h.at.slice(0, 16);
  return rows
    .filter((h) => h.event)
    .filter((h, i, all) => {
      const before = all[i - 1];
      return !before || before.event !== h.event || before.user_id !== h.user_id || minute(before) !== minute(h);
    });
}

function CommentForm({ documentId }: { documentId: string }) {
  const { t, tx } = useI18n();
  const client = useQueryClient();
  const [body, setBody] = useState("");
  const key = useRef(idempotencyKey());
  const send = useMutation({
    mutationFn: () =>
      call(
        api.POST("/api/v1/documents/{document_id}/comments", {
          params: { path: { document_id: documentId } },
          headers: { "Idempotency-Key": key.current },
          body: { body: body.trim() },
        }),
      ),
    onSuccess: () => {
      key.current = idempotencyKey();
      setBody("");
      return client.invalidateQueries({ queryKey: ["document", documentId, "comments"] });
    },
  });
  function submit(event: FormEvent) {
    event.preventDefault();
    if (body.trim()) send.mutate();
  }
  return (
    <form className="mt-4 space-y-2" onSubmit={submit}>
      <Textarea
        aria-label={t("comment.add")}
        placeholder={t("comment.add")}
        maxLength={2000}
        value={body}
        onChange={(e) => {
          key.current = idempotencyKey();
          setBody(e.target.value);
        }}
      />
      {send.error && (
        <p role="alert" className="text-sm text-danger">
          {tx(`error.${send.error instanceof ApiError ? send.error.code : "network"}`)}
        </p>
      )}
      <Button type="submit" size="sm" variant="secondary" loading={send.isPending} disabled={!body.trim()}>
        {t("comment.send")}
      </Button>
    </form>
  );
}

/** History, comments and attachments of a document (shared endpoints). */
export function ContextPanel({ documentId, canComment = false }: { documentId: string; canComment?: boolean }) {
  const { t, tx } = useI18n();
  const path = { params: { path: { document_id: documentId } } };
  const history = useQuery({
    queryKey: ["document", documentId, "history"],
    queryFn: () => call(api.GET("/api/v1/documents/{document_id}/history", path)),
  });
  const comments = useQuery({
    queryKey: ["document", documentId, "comments"],
    queryFn: () => call(api.GET("/api/v1/documents/{document_id}/comments", path)),
  });
  const loading = <Skeleton className="h-16 w-full" />;
  const empty = <EmptyState title={t("shell.context.empty")} />;
  const events = readable(history.data ?? []);
  return (
    <aside
      aria-label={t("shell.context")}
      className="shrink-0 border-t border-border bg-surface p-4 sm:px-6 lg:w-80 lg:border-t-0 lg:border-l lg:px-4"
    >
      <Tabs
        tabs={[
          {
            value: "history",
            label: t("shell.context.history"),
            content: history.isPending ? loading : events.length ? (
              <ol className="space-y-3 text-sm">
                {events.map((h, i) => (
                  <li key={i}>
                    <p className="font-medium text-fg">{tx(`history.${h.event}`)}</p>
                    <p className="text-xs text-fg-muted">
                      {h.user_name ?? t("history.system")}
                      {h.on_behalf_of && ` (${t("delegation.for", { name: h.on_behalf_of })})`} · <DateText value={h.at} />
                    </p>
                    {h.note && <p className="mt-0.5 break-words text-fg">{h.note}</p>}
                  </li>
                ))}
              </ol>
            ) : (
              empty
            ),
          },
          {
            value: "comments",
            label: t("shell.context.comments"),
            content: comments.isPending ? loading : (
              <>
                {comments.data?.length ? (
                  <ul className="space-y-3 text-sm">
                    {comments.data.map((c) => (
                      <li key={c.id}>
                        <p className="text-xs text-fg-muted">
                          <span className="font-medium text-fg">{c.author_name ?? "—"}</span> · <DateText value={c.created_at} />
                        </p>
                        <p className="mt-0.5 break-words whitespace-pre-line text-fg">{c.body}</p>
                      </li>
                    ))}
                  </ul>
                ) : (
                  empty
                )}
                {canComment && <CommentForm documentId={documentId} />}
              </>
            ),
          },
          {
            value: "files",
            label: t("shell.context.files"),
            content: <Attachments target={{ document_id: documentId }} />,
          },
        ]}
      />
    </aside>
  );
}
