import { Bell } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { useMarkAllRead, useNotifications, useShell, useUnreadCount } from "@/api/hooks";
import { Button, DateText, EmptyState, Popover, cn } from "@/design";
import { useI18n } from "@/i18n";

export function NotificationBell() {
  const { t, tx } = useI18n();
  const [open, setOpen] = useState(false);
  const unread = useUnreadCount().data?.unread ?? 0;
  const list = useNotifications(open);
  const types = useShell(true).data?.document_types ?? [];
  const target = (n: { params: Record<string, unknown> }) => {
    if (typeof n.params.path === "string") return n.params.path;
    const path = types.find((d) => d.code === n.params.doc_type)?.web_path;
    return path && n.params.entity_id ? path.replace("{entity_id}", String(n.params.entity_id)) : null;
  };
  const markAll = useMarkAllRead();
  const shown = unread > 99 ? "99+" : String(unread);
  const label = `${t("shell.notifications")}${unread ? `, ${shown}` : ""}`;
  return (
    <Popover
      open={open}
      onOpenChange={setOpen}
      trigger={
        <button type="button" aria-label={label} className={cn("relative rounded-md p-2 text-fg-muted hover:bg-muted hover:text-fg", unread > 0 && "mr-3")}>
          <Bell className="size-5" aria-hidden />
          {unread > 0 && (
            <span className="absolute -top-0.5 left-5 min-w-4 rounded-full bg-danger px-1 text-[10px] leading-4 font-semibold text-danger-fg ring-2 ring-surface">
              {shown}
            </span>
          )}
        </button>
      }
    >
      <div className="flex items-center justify-between border-b border-border px-3 py-2">
        <p className="text-sm font-semibold text-fg">{t("shell.notifications")}</p>
        {unread > 0 && (
          <Button size="sm" variant="ghost" onClick={() => markAll.mutate()} loading={markAll.isPending}>
            {t("shell.notifications.read_all")}
          </Button>
        )}
      </div>
      <ul className="max-h-96 overflow-y-auto">
        {list.data?.items.length === 0 && <EmptyState title={t("shell.notifications.empty")} />}
        {list.data?.items.map((n) => (
          <li key={n.id} className={cn("border-b border-border px-3 py-2 last:border-b-0", !n.read && "bg-brand-soft/50")}>
            {target(n) ? (
              <Link to={target(n)!} onClick={() => setOpen(false)} className="text-sm text-fg hover:text-brand hover:underline">
                {tx(n.message_key, n.params as Record<string, string>)}
              </Link>
            ) : (
              <p className="text-sm text-fg">{tx(n.message_key, n.params as Record<string, string>)}</p>
            )}
            <p className="text-xs text-fg-muted">
              <DateText value={n.created_at} />
            </p>
          </li>
        ))}
      </ul>
      <div className="border-t border-border px-3 py-2">
        <Link to="/settings/notifications" onClick={() => setOpen(false)} className="text-sm font-medium text-brand hover:underline">
          {t("prefs.title")}
        </Link>
      </div>
    </Popover>
  );
}
