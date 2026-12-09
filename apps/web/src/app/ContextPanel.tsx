import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Paperclip } from "lucide-react";
import { useRef } from "react";

import { ApiError, api, call } from "@/api/client";
import { Button, DateText, EmptyState, Skeleton, Tabs } from "@/design";
import { useI18n } from "@/i18n";

/** Right-hand panel of a document: history, comments, attachments (shared endpoints). */
export function ContextPanel({ documentId }: { documentId: string }) {
  const { t, tx, locale } = useI18n();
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
  const client = useQueryClient();
  const picker = useRef<HTMLInputElement>(null);
  const upload = useMutation({
    mutationFn: async (list: File[]) => {
      for (const file of list) {
        const form = new FormData();
        form.append("file", file);
        form.append("document_id", documentId);
        await call(api.POST("/api/v1/files", { body: form as never, bodySerializer: (b: unknown) => b as FormData }));
      }
    },
    onSettled: () => client.invalidateQueries({ queryKey: ["files", documentId] }),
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
            content: (
              <div className="space-y-3">
                <input
                  ref={picker}
                  type="file"
                  multiple
                  hidden
                  aria-label={t("shell.context.upload")}
                  onChange={(e) => {
                    const list = Array.from(e.target.files ?? []);
                    e.target.value = "";
                    if (list.length) upload.mutate(list);
                  }}
                />
                <Button
                  size="sm"
                  variant="secondary"
                  icon={<Paperclip className="size-4" aria-hidden />}
                  loading={upload.isPending}
                  onClick={() => picker.current?.click()}
                >
                  {t("shell.context.upload")}
                </Button>
                {upload.error && (
                  <p role="alert" className="text-sm text-danger">
                    {tx(`error.${upload.error instanceof ApiError ? upload.error.code : "network"}`)}
                  </p>
                )}
                {files.isPending ? (
                  loading
                ) : files.data?.length ? (
                  <ul className="space-y-1 text-sm">
                    {files.data.map((f) => (
                      <li key={f.id} className="flex items-baseline justify-between gap-2">
                        <a className="truncate text-brand hover:underline" href={`/api/v1/files/${f.id}/content`}>
                          {f.filename}
                        </a>
                        <span className="shrink-0 text-xs text-fg-muted">{formatSize(f.size, locale)}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  empty
                )}
              </div>
            ),
          },
        ]}
      />
    </aside>
  );
}

function formatSize(bytes: number, locale: string): string {
  const units = ["B", "KB", "MB", "GB"];
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024; // display only, not money
    unit += 1;
  }
  return `${new Intl.NumberFormat(locale === "tr" ? "tr-TR" : "en-GB", { maximumFractionDigits: 1 }).format(value)} ${units[unit]}`;
}
