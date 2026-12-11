import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Paperclip, Trash2 } from "lucide-react";
import { useRef } from "react";

import { ApiError, api, call } from "@/api/client";
import { Button, EmptyState, Skeleton } from "@/design";
import { useI18n } from "@/i18n";

/** What files hang on: a document, or a module record declared attachable (D-109). */
export type FileTarget = { document_id: string } | { entity: string; entity_id: string };

export function filesKey(target: FileTarget) {
  return ["files", "document_id" in target ? target.document_id : `${target.entity}:${target.entity_id}`];
}

/** File list with upload (and optional delete) for a target; the server checks permissions. */
export function Attachments({
  target,
  canWrite = true,
  canDelete = false,
  label,
}: {
  target: FileTarget;
  canWrite?: boolean;
  canDelete?: boolean;
  /** Accessible name of the upload button when several lists share a screen. */
  label?: string;
}) {
  const { t, tx, locale } = useI18n();
  const client = useQueryClient();
  const picker = useRef<HTMLInputElement>(null);
  const key = filesKey(target);
  const files = useQuery({
    queryKey: key,
    queryFn: () => call(api.GET("/api/v1/files", { params: { query: target } })),
  });
  const upload = useMutation({
    mutationFn: async (list: File[]) => {
      for (const file of list) {
        const form = new FormData();
        form.append("file", file);
        for (const [k, v] of Object.entries(target)) form.append(k, v as string);
        await call(api.POST("/api/v1/files", { body: form as never, bodySerializer: (b: unknown) => b as FormData }));
      }
    },
    onSettled: () => client.invalidateQueries({ queryKey: key }),
  });
  const remove = useMutation({
    mutationFn: (id: string) => call(api.DELETE("/api/v1/files/{attachment_id}", { params: { path: { attachment_id: id } } })),
    onSettled: () => client.invalidateQueries({ queryKey: key }),
  });
  const error = upload.error ?? remove.error;
  const uploadLabel = label ?? t("shell.context.upload");
  return (
    <div className="space-y-3">
      {canWrite && (
        <>
          <input
            ref={picker}
            type="file"
            multiple
            hidden
            aria-label={uploadLabel}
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
            {uploadLabel}
          </Button>
        </>
      )}
      {error && (
        <p role="alert" className="text-sm text-danger">
          {tx(`error.${error instanceof ApiError ? error.code : "network"}`)}
        </p>
      )}
      {files.isPending ? (
        <Skeleton className="h-16 w-full" />
      ) : files.data?.length ? (
        <ul className="space-y-1 text-sm">
          {files.data.map((f) => (
            <li key={f.id} className="flex items-baseline justify-between gap-2">
              <a className="truncate text-brand hover:underline" href={`/api/v1/files/${f.id}/content`}>
                {f.filename}
              </a>
              <span className="flex shrink-0 items-center gap-1 text-xs text-fg-muted">
                {formatSize(f.size, locale)}
                {canDelete && (
                  <Button
                    size="sm"
                    variant="ghost"
                    aria-label={`${t("common.delete")} — ${f.filename}`}
                    icon={<Trash2 className="size-4" aria-hidden />}
                    onClick={() => remove.mutate(f.id)}
                  />
                )}
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState title={t("shell.context.empty")} />
      )}
    </div>
  );
}

export function formatSize(bytes: number, locale: string): string {
  const units = ["B", "KB", "MB", "GB"];
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024; // display only, not money
    unit += 1;
  }
  return `${new Intl.NumberFormat(locale === "tr" ? "tr-TR" : "en-GB", { maximumFractionDigits: 1 }).format(value)} ${units[unit]}`;
}
