import { useQuery } from "@tanstack/react-query";
import { FileSpreadsheet } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router";

import { api, call, type Schemas } from "@/api/client";
import { exportUrl } from "@/app/list/exportUrl";
import { useCursorList } from "@/app/list/views";
import { Badge, Button, Card, DateInput, DateText, Dialog, DownloadLink, EmptyState, Field, Select, Skeleton, Table, Td, Th, Tr, type Tone } from "@/design";
import { useI18n } from "@/i18n";

import { AdminHeading } from "./AdminLayout";

type Entry = Schemas["AuditOut"];
type Change = Entry["changes"][number];

const ALL = "__all__";
const BRIEF = 2; // changes named in the list; the rest are in the dialog
const TONE: Record<string, Tone> = { insert: "success", create: "success", update: "brand", delete: "danger", login_failed: "warning" };

function useLabels() {
  const { tx } = useI18n();
  const or = (key: string, fallback: string) => {
    const text = tx(key);
    return text === key ? fallback : text;
  };
  return {
    action: (code: string) => or(`audit.action.${code}`, code),
    entity: (code: string) => or(`audit.entity.${code}`, code),
    field: (code: string) => or(`audit.field.${code}`, code),
  };
}

function Brief({ changes }: { changes: Change[] }) {
  const { t } = useI18n();
  const label = useLabels();
  const more = changes.length - BRIEF;
  return (
    <span className="line-clamp-2 break-words text-fg-muted">
      {changes.slice(0, BRIEF).map((c) => `${label.field(c.field)}: ${[c.old, c.new].filter((v) => v !== null).join(" → ")}`).join("; ")}
      {more > 0 && ` · ${t("audit.more_changes", { count: more })}`}
    </span>
  );
}

function Detail({ entry, onClose }: { entry: Entry; onClose: () => void }) {
  const { t } = useI18n();
  const navigate = useNavigate();
  const label = useLabels();
  return (
    <Dialog
      open
      onOpenChange={(o) => !o && onClose()}
      title={t("audit.detail")}
      footer={
        <>
          {entry.path && (
            <Button variant="secondary" onClick={() => navigate(entry.path!)}>
              {t("audit.open")}
            </Button>
          )}
          <Button onClick={onClose}>{t("common.close")}</Button>
        </>
      }
    >
      <p className="mb-3 text-sm text-fg">
        <DateText value={entry.at} /> · {entry.user ?? t("audit.system")} · {label.entity(entry.entity)}
        {entry.subject && ` · ${entry.subject}`} · {label.action(entry.action)}
      </p>
      <div className="max-h-96 overflow-y-auto">
        <Table aria-label={t("audit.detail")}>
          <thead>
            <tr>
              <Th>{t("audit.field")}</Th>
              <Th>{t("audit.old")}</Th>
              <Th>{t("audit.new")}</Th>
            </tr>
          </thead>
          <tbody>
            {entry.changes.map((c) => (
              <Tr key={c.field}>
                <Td>{label.field(c.field)}</Td>
                <Td className="break-all">{c.old ?? "—"}</Td>
                <Td className="break-all">{c.new ?? "—"}</Td>
              </Tr>
            ))}
          </tbody>
        </Table>
      </div>
    </Dialog>
  );
}

/** /admin/audit — who changed what in the organization, newest first. */
export function AdminAudit() {
  const { t, locale } = useI18n();
  const label = useLabels();
  const [filter, setFilter] = useState<{ user_id?: string; entity?: string; date_from?: string; date_to?: string }>({});
  const [open, setOpen] = useState<Entry | null>(null);
  const set = (name: keyof typeof filter, value: string) => setFilter((f) => ({ ...f, [name]: value && value !== ALL ? value : undefined }));
  const people = useQuery({ queryKey: ["admin", "users"], queryFn: () => call(api.GET("/api/v1/admin/users")) });
  const types = useQuery({ queryKey: ["admin", "audit", "types"], queryFn: () => call(api.GET("/api/v1/admin/audit/types")) });
  const list = useCursorList(["admin", "audit", filter, locale], (cursor) =>
    call(api.GET("/api/v1/admin/audit", { params: { query: { ...filter, lang: locale, cursor } } })),
  );
  const href = exportUrl("/api/v1/admin/audit.xlsx", filter, { columns: [], sorting: [], filter: "" }, locale);
  return (
    <div className="space-y-4">
      <AdminHeading
        title={t("audit.title")}
        action={
          <DownloadLink href={href} icon={<FileSpreadsheet className="size-4" aria-hidden />}>
            {t("list.export")}
          </DownloadLink>
        }
      />
      <p className="text-sm text-fg-muted">{t("audit.intro")} {t("audit.excel_limit")}</p>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Field label={t("audit.user")}>
          {(p) => (
            <Select
              {...p}
              value={filter.user_id ?? ALL}
              onValueChange={(v) => set("user_id", v)}
              options={[{ value: ALL, label: t("audit.all_people") }, ...(people.data ?? []).map((u) => ({ value: u.id, label: u.display_name }))]}
            />
          )}
        </Field>
        <Field label={t("audit.entity")}>
          {(p) => (
            <Select
              {...p}
              value={filter.entity ?? ALL}
              onValueChange={(v) => set("entity", v)}
              options={[
                { value: ALL, label: t("audit.all_types") },
                ...(types.data?.entities ?? [])
                  .map((e) => ({ value: e, label: label.entity(e) }))
                  .sort((a, b) => a.label.localeCompare(b.label, locale)),
              ]}
            />
          )}
        </Field>
        <Field label={t("audit.from")}>{(p) => <DateInput {...p} value={filter.date_from ?? ""} onValueChange={(v, ok) => ok !== false && set("date_from", v)} />}</Field>
        <Field label={t("audit.to")}>{(p) => <DateInput {...p} value={filter.date_to ?? ""} onValueChange={(v, ok) => ok !== false && set("date_to", v)} />}</Field>
      </div>
      <Card>
        {list.error ? (
          <EmptyState title={t("list.error")} action={<Button variant="secondary" onClick={list.retry}>{t("list.retry")}</Button>} />
        ) : list.loading ? (
          <Skeleton className="h-64" />
        ) : list.rows.length === 0 ? (
          <EmptyState title={t("audit.empty")} />
        ) : (
          <>
            <Table aria-label={t("audit.title")}>
              <thead>
                <tr>
                  <Th>{t("audit.at")}</Th>
                  <Th>{t("audit.user")}</Th>
                  <Th>{t("audit.action")}</Th>
                  <Th>{t("audit.entity")}</Th>
                  <Th>{t("audit.subject")}</Th>
                  <Th>{t("audit.changes")}</Th>
                </tr>
              </thead>
              <tbody>
                {list.rows.map((e) => (
                  <Tr key={e.id}>
                    <Td><DateText value={e.at} /></Td>
                    <Td>{e.user ?? t("audit.system")}</Td>
                    <Td><Badge tone={TONE[e.action] ?? "neutral"}>{label.action(e.action)}</Badge></Td>
                    <Td>{label.entity(e.entity)}</Td>
                    <Td>{[e.subject, e.project].filter(Boolean).join(" · ") || "—"}</Td>
                    <Td className="max-w-md">
                      {e.changes.length > 0 ? (
                        <button type="button" className="text-left text-sm hover:underline" onClick={() => setOpen(e)}>
                          <Brief changes={e.changes} />
                        </button>
                      ) : (
                        "—"
                      )}
                    </Td>
                  </Tr>
                ))}
              </tbody>
            </Table>
            {list.hasMore && (
              <Button variant="ghost" className="mt-3 w-full" loading={list.loadingMore} onClick={list.onLoadMore}>
                {t("list.more")}
              </Button>
            )}
          </>
        )}
      </Card>
      {open && <Detail entry={open} onClose={() => setOpen(null)} />}
    </div>
  );
}
