import { useEffect, useRef, type ReactNode } from "react";
import { Navigate, NavLink, Outlet, useLocation } from "react-router";

import { useProject } from "@/app/project";
import { EmptyState, PageTitle, cn } from "@/design";
import { useI18n, type MessageKey } from "@/i18n";

/** Administration pages with the permission each needs; the first allowed one opens. */
export const ADMIN_SECTIONS: { path: string; label: MessageKey; permission: string }[] = [
  { path: "/admin/users", label: "admin.users", permission: "core.users.manage" },
  { path: "/admin/projects", label: "admin.projects", permission: "core.projects.manage" },
  { path: "/admin/settings", label: "admin.settings", permission: "core.settings.manage" },
  { path: "/admin/cost-codes", label: "admin.cost_codes", permission: "core.settings.manage" },
  { path: "/admin/approval-rules", label: "admin.approval_rules", permission: "core.approvals.manage" },
  { path: "/admin/modules", label: "admin.modules", permission: "core.settings.manage" },
  { path: "/admin/audit", label: "audit.title", permission: "core.audit.read" },
];

export function useAdminSections() {
  const { canOrg } = useProject();
  return ADMIN_SECTIONS.filter((s) => canOrg(s.permission));
}

export function AdminIndex() {
  const { t } = useI18n();
  const first = useAdminSections()[0];
  return first ? <Navigate to={first.path} replace /> : <EmptyState title={t("error.forbidden")} />;
}

/** Shared frame of /admin/*: section links over the page. */
export function AdminLayout() {
  const { t } = useI18n();
  const nav = useRef<HTMLElement>(null);
  const { pathname } = useLocation();
  useEffect(() => {
    // On a phone the open section may be beyond the edge.
    nav.current?.querySelector('[aria-current="page"]')?.scrollIntoView?.({ block: "nearest", inline: "center" });
  }, [pathname]);
  return (
    <div className="space-y-4 p-4 sm:p-6">
      <nav ref={nav} aria-label={t("admin.sections")} className="flex gap-1 overflow-x-auto border-b border-border">
        {useAdminSections().map((s) => (
          <NavLink
            key={s.path}
            to={s.path}
            className={({ isActive }) =>
              cn(
                "-mb-px border-b-2 px-3 py-2 text-sm whitespace-nowrap",
                isActive ? "border-brand font-medium text-fg" : "border-transparent text-fg-muted hover:text-fg",
              )
            }
          >
            {t(s.label)}
          </NavLink>
        ))}
      </nav>
      <Outlet />
    </div>
  );
}

/** Heading of one administration page with its main action. */
export function AdminHeading({ title, action }: { title: string; action?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-2">
      <PageTitle>{title}</PageTitle>
      {action}
    </div>
  );
}
