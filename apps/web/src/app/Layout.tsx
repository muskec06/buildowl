import { FileSignature, Inbox, LayoutDashboard, LogOut, Moon, Palette, ReceiptText, Sun, type LucideIcon } from "lucide-react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router";

import { usePendingApprovals, useLogout, type Me, type Shell } from "@/api/hooks";
import { Button, Select, cn, useDesign } from "@/design";
import { useI18n } from "@/i18n";

import { CommandPalette, type Command } from "./CommandPalette";
import { NotificationBell } from "./Notifications";
import { useProject } from "./project";

const ICONS: Record<string, LucideIcon> = { "contract.menu": FileSignature, "contract.menu.claims": ReceiptText };

function NavItem({
  to,
  label,
  icon: Icon,
  active,
  badge,
}: {
  to: string;
  label: string;
  icon: LucideIcon;
  active?: boolean;
  badge?: number;
}) {
  return (
    <NavLink
      to={to}
      end={to === "/"}
      className={({ isActive }) =>
        cn(
          "flex items-center gap-2.5 rounded-md px-2.5 py-2 text-sm",
          (active ?? isActive) ? "bg-brand-soft font-medium text-brand" : "text-fg-muted hover:bg-muted hover:text-fg",
        )
      }
    >
      <Icon className="size-4" aria-hidden />
      <span className="flex-1">{label}</span>
      {badge ? (
        <span className="rounded-full bg-danger px-1.5 text-[11px] font-semibold text-white" aria-label={String(badge)}>
          {badge > 99 ? "99+" : badge}
        </span>
      ) : null}
    </NavLink>
  );
}

/** The menu path that best matches the location (longest prefix), so /contract/claims
 *  highlights "Hakedişler" and /contract/12 highlights "Sözleşmeler". */
function bestMatch(paths: string[], pathname: string): string | undefined {
  return paths
    .filter((p) => pathname === p || pathname.startsWith(`${p}/`))
    .sort((a, b) => b.length - a.length)[0];
}

export function Layout({ me, shell }: { me: Me; shell: Shell }) {
  const { t, tx } = useI18n();
  const { theme, setTheme } = useDesign();
  const { projects, current, select } = useProject();
  const navigate = useNavigate();
  const logout = useLogout();
  const { pathname } = useLocation();
  const pending = usePendingApprovals();
  const activeMenu = bestMatch(
    shell.menu.map((m) => m.path),
    pathname,
  );

  const commands: Command[] = [
    { id: "home", label: t("shell.home"), run: () => navigate("/") },
    { id: "approvals", label: t("approvals.title"), run: () => navigate("/approvals") },
    ...shell.menu.map((m) => ({ id: m.path, label: tx(m.key), run: () => navigate(m.path) })),
    ...projects.map((p) => ({ id: `project-${p.id}`, label: `${t("shell.project")}: ${p.code} — ${p.name}`, run: () => select(p.id) })),
    { id: "showcase", label: t("shell.showcase"), run: () => navigate("/vitrin") },
    { id: "theme", label: t(theme === "light" ? "theme.dark" : "theme.light"), run: () => setTheme(theme === "light" ? "dark" : "light") },
    { id: "logout", label: t("shell.logout"), run: () => logout.mutate() },
  ];

  return (
    <div className="flex h-full">
      <nav aria-label={t("shell.menu")} className="flex w-60 shrink-0 flex-col gap-1 border-r border-border bg-surface p-3">
        <p className="px-2.5 pb-3 text-base font-semibold text-brand">{t("app.name")}</p>
        <div className="pb-3">
          <Select
            aria-label={t("shell.project")}
            value={current?.id}
            onValueChange={select}
            placeholder={t("shell.project.none")}
            options={projects.map((p) => ({ value: p.id, label: `${p.code} — ${p.name}` }))}
          />
        </div>
        <NavItem to="/" label={t("shell.home")} icon={LayoutDashboard} />
        <NavItem to="/approvals" label={t("approvals.title")} icon={Inbox} badge={pending.data?.length} />
        {shell.menu.map((m) => (
          <NavItem key={m.path} to={m.path} label={tx(m.key)} icon={ICONS[m.key] ?? LayoutDashboard} active={activeMenu === m.path} />
        ))}
        <div className="mt-auto">
          <NavItem to="/vitrin" label={t("shell.showcase")} icon={Palette} />
        </div>
      </nav>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 shrink-0 items-center gap-3 border-b border-border bg-surface px-4">
          <CommandPalette commands={commands} />
          <div className="ml-auto flex items-center gap-1">
            <button
              type="button"
              aria-label={t(theme === "light" ? "theme.dark" : "theme.light")}
              onClick={() => setTheme(theme === "light" ? "dark" : "light")}
              className="rounded-md p-2 text-fg-muted hover:bg-muted hover:text-fg"
            >
              {theme === "light" ? <Moon className="size-5" aria-hidden /> : <Sun className="size-5" aria-hidden />}
            </button>
            <NotificationBell />
            <span className="px-2 text-sm text-fg" aria-label={t("shell.user")}>
              {me.display_name}
            </span>
            <Button variant="ghost" size="sm" icon={<LogOut className="size-4" aria-hidden />} onClick={() => logout.mutate()}>
              {t("shell.logout")}
            </Button>
          </div>
        </header>
        <main className="min-h-0 flex-1 overflow-y-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
