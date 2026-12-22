import { useQuery } from "@tanstack/react-query";
import { createColumnHelper } from "@tanstack/react-table";
import { Plus } from "lucide-react";
import { useMemo, useState } from "react";

import { api, call } from "@/api/client";
import { useMe } from "@/api/hooks";
import { exportUrl } from "@/app/list/exportUrl";
import { Badge, Button, DataTable, DateText, emptyViewState } from "@/design";
import { useI18n } from "@/i18n";

import { AdminHeading } from "./AdminLayout";
import { useAdminProjects } from "./Projects";
import { UserDialog, useRoles, type Account } from "./UserDialog";

/** /admin/users — accounts, organization roles and project roles. */
export function AdminUsers() {
  const { t, locale } = useI18n();
  const me = useMe();
  const { roles, roleName } = useRoles();
  const projects = useAdminProjects();
  const list = useQuery({ queryKey: ["admin", "users"], queryFn: () => call(api.GET("/api/v1/admin/users")) });
  const [state, setState] = useState(emptyViewState);
  const [editing, setEditing] = useState<string | null>(null); // user id or "new"
  const account = list.data?.find((u) => u.id === editing);

  const columns = useMemo(() => {
    const c = createColumnHelper<Account>();
    const projectCode = new Map((projects.data ?? []).map((p) => [p.id, p.code]));
    const access = (u: Account) =>
      [...u.roles.map(roleName), ...u.project_roles.map((p) => `${projectCode.get(p.project_id) ?? "?"}: ${roleName(p.role)}`)].join(", ");
    const status = (u: Account) => (u.is_active ? (u.locked ? "locked" : "active") : "closed");
    return [
      c.accessor("display_name", { header: t("admin.users.name"), meta: { label: t("admin.users.name"), card: "title" } }),
      c.accessor("email", { header: t("admin.users.email"), meta: { label: t("admin.users.email") } }),
      c.accessor(access, {
        id: "access",
        header: t("admin.users.access"),
        meta: { label: t("admin.users.access") },
        cell: (v) => v.getValue() || <Badge tone="warning">{t("admin.users.access.none")}</Badge>,
      }),
      c.accessor((u) => t(`admin.users.status.${status(u)}`), {
        id: "status",
        header: t("admin.users.status"),
        meta: { label: t("admin.users.status") },
        cell: (v) => {
          const s = status(v.row.original);
          return <Badge tone={s === "active" ? "success" : s === "locked" ? "danger" : "neutral"}>{v.getValue()}</Badge>;
        },
      }),
      c.accessor((u) => t(u.totp_enabled ? "admin.users.totp.on" : "admin.users.totp.off"), {
        id: "totp",
        header: t("admin.users.totp"),
        meta: { label: t("admin.users.totp") },
      }),
      c.accessor("last_login_at", {
        header: t("admin.users.last_login"),
        meta: { label: t("admin.users.last_login") },
        cell: (v) => <DateText value={v.getValue()} />,
      }),
    ];
  }, [t, roleName, projects.data]);

  return (
    <>
      <AdminHeading
        title={t("admin.users")}
        action={
          <Button icon={<Plus className="size-4" aria-hidden />} onClick={() => setEditing("new")}>
            {t("admin.users.new")}
          </Button>
        }
      />
      <DataTable
        label={t("admin.users")}
        columns={columns}
        data={list.data ?? []}
        getRowId={(u) => u.id}
        state={state}
        onStateChange={setState}
        loading={list.isPending}
        error={list.error ? t("list.error") : undefined}
        onRetry={() => void list.refetch()}
        onRowOpen={(u) => setEditing(u.id)}
        exportHref={(view) => exportUrl("/api/v1/admin/users.xlsx", {}, view, locale)}
        empty={{ title: t("admin.users.empty") }}
      />
      {(editing === "new" || account) && (
        <UserDialog
          key={editing}
          account={account ?? null}
          own={account?.id === me.data?.id}
          roles={roles}
          projects={projects.data ?? []}
          onClose={() => setEditing(null)}
        />
      )}
    </>
  );
}
