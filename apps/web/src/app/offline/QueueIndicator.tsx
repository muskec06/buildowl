import { CloudOff, CloudUpload, RotateCw, Trash2 } from "lucide-react";
import { useState } from "react";

import { Button, Popover, cn } from "@/design";
import { useI18n } from "@/i18n";

import { useOnline, useQueueEntries } from "./hooks";
import { offlineQueue } from "./queue";

/** Header indicator: offline state and writes waiting to be sent (retry / discard). */
export function QueueIndicator() {
  const { t, tx } = useI18n();
  const entries = useQueueEntries();
  const online = useOnline();
  const [open, setOpen] = useState(false);
  if (online && entries.length === 0) return null;
  const failed = entries.filter((e) => e.state === "failed").length;
  const label = online
    ? t("offline.queue.waiting", { count: entries.length })
    : `${t("offline.offline")}${entries.length ? ` · ${t("offline.queue.waiting", { count: entries.length })}` : ""}`;
  const Icon = online ? CloudUpload : CloudOff;
  return (
    <Popover
      open={open}
      onOpenChange={setOpen}
      trigger={
        <button
          type="button"
          aria-label={label}
          className={cn("flex items-center gap-1 rounded-md p-2 text-fg-muted hover:bg-muted hover:text-fg", failed > 0 && "text-danger")}
        >
          <Icon className="size-5" aria-hidden />
          {entries.length > 0 && <span className="text-xs font-semibold tabular-nums">{entries.length}</span>}
        </button>
      }
    >
      <div className="space-y-2 p-3 text-sm">
        <p className="font-medium text-fg">{online ? t("offline.queue.title") : t("offline.offline_hint")}</p>
        {entries.length === 0 ? (
          <p className="text-fg-muted">{t("offline.queue.empty")}</p>
        ) : (
          <ul aria-label={t("offline.queue.title")} className="max-h-72 space-y-2 overflow-y-auto">
            {entries.map((e) => (
              <li key={e.id} className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="truncate text-fg">{e.label}</p>
                  <p className={cn("text-xs", e.state === "failed" ? "text-danger" : "text-fg-muted")}>
                    {e.state === "failed" ? tx(`error.${e.error ?? "unexpected"}`) : t("offline.queue.pending")}
                  </p>
                </div>
                <span className="flex shrink-0 gap-1">
                  <Button size="sm" variant="ghost" aria-label={`${t("offline.queue.retry")} — ${e.label}`} icon={<RotateCw className="size-4" aria-hidden />} onClick={() => void offlineQueue.retry(e.id)} />
                  {e.state === "failed" && (
                    <Button size="sm" variant="ghost" aria-label={`${t("offline.queue.discard")} — ${e.label}`} icon={<Trash2 className="size-4" aria-hidden />} onClick={() => void offlineQueue.discard(e.id)} />
                  )}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Popover>
  );
}
