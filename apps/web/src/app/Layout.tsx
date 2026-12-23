import {
  Activity, Banknote, Building2, CalendarRange, Calculator, Camera, ClipboardList, ClipboardX, Coins, FileSignature,
  FileText, Inbox, LayoutDashboard, LogOut, Menu, MessageCircleQuestion, Moon, Network, Package, ReceiptText,
  Settings, ShoppingCart, Sun, TrendingUp, UserRound, Wallet, type LucideIcon,
} from "lucide-react";
import { useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router";

import { useAssistantUsage, usePendingApprovals, useLogout, type Me, type Shell } from "@/api/hooks";
import { Button, Logo, Select, cn, useDesign } from "@/design";
import { useI18n } from "@/i18n";

import { useAdminSections } from "./admin/AdminLayout";
import { AssistantPanel } from "./assistant/AssistantPanel";
import { CommandPalette, type Command } from "./CommandPalette";
import { NotificationBell } from "./Notifications";
import { usePush } from "./push/usePush";
import { useOfflineQueue } from "./offline/hooks";
import { QueueIndicator } from "./offline/QueueIndicator";
import { useProject } from "./project";

/** Icon names a module manifest may use (MenuItem.icon). */
const ICONS: Record<string, LucideIcon> = {
  "file-signature": FileSignature,
  receipt: ReceiptText,
  wallet: Wallet,
  banknote: Banknote,
  calculator: Calculator,
  coins: Coins,
  "shopping-cart": ShoppingCart,
  package: Package,
  building: Building2,
  camera: Camera,
  clipboard: ClipboardList,
  "trending-up": TrendingUp,
  "clipboard-x": ClipboardX,
  calendar: CalendarRange,
};

/** Menu entries under their manifest heading, in menu order; entries without one come last. */
function grouped(menu: Shell["menu"]): [string, Shell["menu"]][] {
  const groups = new Map<string, Shell["menu"]>();
  for (const item of menu) groups.set(item.group ?? "", [...(groups.get(item.group ?? "") ?? []), item]);
  return [...groups].sort(([a], [b]) => Number(!a) - Number(!b));
}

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
          "flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-sm max-md:py-2.5",
          (active ?? isActive) ? "bg-brand-soft font-medium text-brand" : "text-fg-muted hover:bg-muted hover:text-fg",
        )
      }
    >
      <Icon className="size-4 shrink-0" aria-hidden />
      <span className="flex-1">{label}</span>
      {badge ? (
        <span className="rounded-full bg-danger px-1.5 text-[11px] font-semibold text-danger-fg">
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
  const { projects, current, select, can, canOrg } = useProject();
  const adminSections = useAdminSections();
  const navigate = useNavigate();
  usePush();
  const logout = useLogout();
  const { pathname } = useLocation();
  const pending = usePendingApprovals();
  const assistantUsage = useAssistantUsage(can("assistant.use"));
  const assistantReady = !!assistantUsage.data?.enabled && assistantUsage.data.available;
  const [assistantOpen, setAssistantOpen] = useState(false);
  useOfflineQueue(me.id);
  // Below md the menu is a drawer over the page (phones on site), open for the page it was
  // opened on: navigating elsewhere closes it.
  const [menuAt, setMenuAt] = useState<string | null>(null);
  const menuOpen = menuAt === pathname;
  const setMenuOpen = (open: boolean) => setMenuAt(open ? pathname : null);
  const activeMenu = bestMatch(
    shell.menu.map((m) => m.path),
    pathname,
  );

  const commands: Command[] = [
    { id: "home", label: t("shell.home"), run: () => navigate("/") },
    { id: "approvals", label: t("approvals.title"), run: () => navigate("/approvals") },
    ...shell.menu.map((m) => ({ id: m.path, label: tx(m.key), run: () => navigate(m.path) })),
    ...projects.map((p) => ({ id: `project-${p.id}`, label: `${t("shell.project")}: ${p.code} — ${p.name}`, run: () => select(p.id) })),
    { id: "projects", label: t("projects.title"), run: () => navigate("/projects") },
    { id: "structure", label: t("structure.title"), run: () => navigate("/structure") },
    ...adminSections.map((s) => ({ id: s.path, label: `${t("admin.title")}: ${t(s.label)}`, run: () => navigate(s.path) })),
    ...(canOrg("core.system.read")
      ? [
          { id: "system", label: t("system.title"), run: () => navigate("/system") },
          { id: "showcase", label: t("shell.showcase"), run: () => navigate("/vitrin") },
        ]
       : []),
    ...(assistantReady ? [{ id: "assistant", label: t("assistant.chat.open"), run: () => setAssistantOpen(true) }] : []),
    ...(can("assistant.use") ? [{ id: "report", label: t("assistant.report.open"), run: () => navigate("/assistant/report") }] : []),
    { id: "account", label: t("account.title"), run: () => navigate("/account") },
    { id: "prefs", label: t("prefs.title"), run: () => navigate("/settings/notifications") },
    { id: "theme", label: t(theme === "light" ? "theme.dark" : "theme.light"), run: () => setTheme(theme === "light" ? "dark" : "light") },
    { id: "logout", label: t("shell.logout"), run: () => logout.mutate() },
  ];

  return (
    <div className="flex h-full">
      {menuOpen && <div aria-hidden className="fixed inset-0 z-20 bg-black/40 md:hidden" onClick={() => setMenuOpen(false)} />}
      <nav
        aria-label={t("shell.menu")}
        onClick={(e) => (e.target as HTMLElement).closest("a") && setMenuOpen(false)}
        className={cn(
          "fixed inset-y-0 left-0 z-30 w-60 shrink-0 flex-col gap-1 overflow-y-auto border-r border-border bg-surface p-3 md:static md:flex",
          menuOpen ? "flex" : "hidden",
        )}
      >
        <div className="px-2 pb-3">
          <Logo name={t("app.name")} />
        </div>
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
        <NavItem to="/approvals" label={t("approvals.menu")} icon={Inbox} badge={pending.data?.length} />
        {projects.length > 1 && <NavItem to="/projects" label={t("projects.title")} icon={Building2} />}
        {grouped(shell.menu).map(([group, items]) => (
          <div key={group} className="flex flex-col gap-0.5 pt-3">
            {group && <p className="px-2.5 pb-1 text-xs font-medium text-fg-muted">{tx(group)}</p>}
            {items.map((m) => (
              <NavItem key={m.path} to={m.path} label={tx(m.key)} icon={ICONS[m.icon ?? ""] ?? FileText} active={activeMenu === m.path} />
            ))}
          </div>
        ))}
        <div className="mt-auto pt-3">
          <div className="sm:hidden">
            <NavItem to="/account" label={t("account.title")} icon={UserRound} />
          </div>
          {can("core.structure.write") && <NavItem to="/structure" label={t("structure.title")} icon={Network} />}
          {adminSections.length > 0 && <NavItem to="/admin" label={t("admin.title")} icon={Settings} />}
          {canOrg("core.system.read") && <NavItem to="/system" label={t("system.title")} icon={Activity} />}
        </div>
      </nav>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 shrink-0 items-center gap-2 border-b border-border bg-surface px-2 sm:gap-3 sm:px-4">
          <button
            type="button"
            aria-label={t("shell.menu.open")}
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen(!menuOpen)}
            className="rounded-md p-2 text-fg-muted hover:bg-muted hover:text-fg md:hidden"
          >
            <Menu className="size-5" aria-hidden />
          </button>
          <CommandPalette
            commands={commands}
            onRecord={(hit) => {
              if (hit.project_id) select(hit.project_id); // the menu and lists follow the record
              navigate(hit.path);
            }}
          />
          <div className="ml-auto flex items-center gap-1">
            <button
              type="button"
              aria-label={t(theme === "light" ? "theme.dark" : "theme.light")}
              onClick={() => setTheme(theme === "light" ? "dark" : "light")}
              className="rounded-md p-2 text-fg-muted hover:bg-muted hover:text-fg"
            >
              {theme === "light" ? <Moon className="size-5" aria-hidden /> : <Sun className="size-5" aria-hidden />}
            </button>
            {assistantReady && (
              <button
                type="button"
                aria-label={t("assistant.chat.open")}
                aria-pressed={assistantOpen}
                onClick={() => setAssistantOpen(!assistantOpen)}
                className="rounded-md p-2 text-fg-muted hover:bg-muted hover:text-fg"
              >
                <MessageCircleQuestion className="size-5" aria-hidden />
              </button>
            )}
            <QueueIndicator />
            <NotificationBell />
            <NavLink to="/account" title={t("account.title")} className="hidden max-w-48 truncate rounded-md px-2 py-1.5 text-sm text-fg hover:bg-muted sm:block">
              {me.display_name}
            </NavLink>
            <Button variant="ghost" size="sm" aria-label={t("shell.logout")} icon={<LogOut className="size-4" aria-hidden />} onClick={() => logout.mutate()}>
              <span className="hidden sm:inline">{t("shell.logout")}</span>
            </Button>
          </div>
        </header>
        <main className="min-h-0 flex-1 overflow-y-auto">
          <Outlet />
        </main>
      </div>
      {assistantReady && assistantOpen && (
        <AssistantPanel
          projectId={current?.id}
          screenLabel={(path) => {
            const item = shell.menu.find((m) => m.path === path);
            return item ? tx(item.key) : path === "/" ? t("shell.home") : path;
          }}
          onClose={() => setAssistantOpen(false)}
        />
      )}
    </div>
  );
}
