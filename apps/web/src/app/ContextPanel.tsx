import { useQuery } from "@tanstack/react-query";

import { api, call } from "@/api/client";
import { DateText, EmptyState, Skeleton, Tabs } from "@/design";
import { useI18n } from "@/i18n";

/** Right-hand panel of a document: history, comments, attachments (shared endpoints). */
export function ContextPanel({ documentId }: { documentId: string }) {
  const { t } = useI18n();
  const path = { params: { path: { document_id: documentId } } };
  const history = useQuery({
    queryKey: ["document", documentId, "history"],
    queryFn: () => call(api.GET("/api/v1/documents/{document_id}/history", path)),
  });
  const comments = useQuery({
    queryKey: ["document", documentId, "comments"],
    queryFn: () => call(api.GET("/api/v1/documents/{document_id}/comments", path)),
  });
  const files = useQuery({
    queryKey: ["files", documentId],
    queryFn: () => call(api.GET("/api/v1/files", { params: { query: { document_id: documentId } } })),
  });
  const loading = <Skeleton className="h-16 w-full" />;
  const empty = <EmptyState title={t("shell.context.empty")} />;
  return (
    <aside aria-label={t("shell.context")} className="w-80 shrink-0 border-l border-border bg-surface p-4">
      <Tabs
        tabs={[
          {
            value: "history",
            label: t("shell.context.history"),
            content: history.isPending ? loading : history.data?.length ? (
              <ol className="space-y-2 text-sm">
                {history.data.map((h, i) => (
                  <li key={i} className="text-fg">
                    <span className="font-medium">{h.action}</span>{" "}
                    <span className="text-fg-muted">
                      <DateText value={h.at} />
                    </span>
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
            content: comments.isPending ? loading : comments.data?.length ? (
              <ul className="space-y-2 text-sm">
                {comments.data.map((c) => (
                  <li key={c.id} className="text-fg">
                    {c.body}
                  </li>
                ))}
              </ul>
            ) : (
              empty
            ),
          },
          {
            value: "files",
            label: t("shell.context.files"),
            content: files.isPending ? loading : files.data?.length ? (
              <ul className="space-y-1 text-sm">
                {files.data.map((f) => (
                  <li key={f.id}>
                    <a className="text-brand hover:underline" href={`/api/v1/files/${f.id}/content`}>
                      {f.filename}
                    </a>
                  </li>
                ))}
              </ul>
            ) : (
              empty
            ),
          },
        ]}
      />
    </aside>
  );
}
