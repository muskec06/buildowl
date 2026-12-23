import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Construction, SearchX } from "lucide-react";
import { Suspense, useEffect } from "react";
import { createBrowserRouter, Link, RouterProvider, useLocation } from "react-router";

import { ApiError } from "@/api/client";
import { LOGIN, useMe, useShell, type Me, type Shell } from "@/api/hooks";
import { EmptyState, Skeleton, usePageTitle } from "@/design";
import { rememberLocale, useI18n } from "@/i18n";
import { MODULE_SCREENS } from "@/modules";
import { Showcase } from "@/showcase/Showcase";

import { AdminIndex, AdminLayout } from "./admin/AdminLayout";
import { AdminApprovalRules } from "./admin/ApprovalRules";
import { AdminCostCodes } from "./admin/CostCodes";
import { AdminAudit } from "./admin/Audit";
import { AdminModules } from "./admin/Modules";
import { AdminProjects } from "./admin/Projects";
import { AdminSettings } from "./admin/Settings";
import { AdminUsers } from "./admin/Users";
import { Dashboard } from "./dashboard/Dashboard";
import { ProjectsOverview } from "./projects/ProjectsOverview";
import { ProjectStructure } from "./structure/ProjectStructure";
import { ApprovalsInbox } from "./approvals/ApprovalsInbox";
import { Deputies } from "./approvals/Deputies";
import { Layout } from "./Layout";
import { Login } from "./Login";
import { Account } from "./account/Account";
import { ForcedPasswordChange, KEEP_SESSION, ResetPassword } from "./PasswordScreens";
import { NotificationPreferences } from "./NotificationPreferences";
import { SystemStatus } from "./system/SystemStatus";
import { ReportDraft } from "./assistant/ReportDraft";
import { ProjectProvider } from "./project";

function Coming() {
  const { t } = useI18n();
  return (
    <EmptyState
      icon={<Construction className="size-8" aria-hidden />}
      title={t("shell.coming")}
      body={t("shell.coming.body")}
    />
  );
}

function NotFound() {
  const { t } = useI18n();
  const { pathname } = useLocation();
  usePageTitle(t("shell.not_found"));
  return (
    <EmptyState
      icon={<SearchX className="size-8" aria-hidden />}
      title={t("shell.not_found")}
      body={t("shell.not_found.body", { path: pathname })}
      action={
        <Link to="/" className="text-sm font-medium text-brand hover:underline">
          {t("shell.not_found.home")}
        </Link>
      }
    />
  );
}

function routes(me: Me, shell: Shell) {
  return createBrowserRouter([
    {
      path: "/",
      element: <Layout me={me} shell={shell} />,
      children: [
        { index: true, element: <Dashboard me={me} widgets={shell.widgets} /> },
        // One mount per module, at the first segment of its menu paths (e.g. /contract/*).
        ...[...new Set(shell.menu.map((m) => m.module))].map((module) => {
          const Screen = MODULE_SCREENS[module];
          const base = shell.menu.find((m) => m.module === module)!.path.split("/")[1];
          return {
            path: `${base}/*`,
            element: Screen ? (
              <Suspense fallback={<Skeleton className="m-6 h-40" />}>
                <Screen />
              </Suspense>
            ) : (
              <Coming />
            ),
          };
        }),
        { path: "approvals", element: <ApprovalsInbox /> },
        { path: "approvals/deputies", element: <Deputies /> },
        { path: "projects", element: <ProjectsOverview /> },
        { path: "structure", element: <ProjectStructure /> },
        { path: "system", element: <SystemStatus /> },
        {
          path: "admin",
          element: <AdminLayout />,
          children: [
            { index: true, element: <AdminIndex /> },
            { path: "users", element: <AdminUsers /> },
            { path: "projects", element: <AdminProjects /> },
            { path: "settings", element: <AdminSettings /> },
            { path: "cost-codes", element: <AdminCostCodes /> },
            { path: "approval-rules", element: <AdminApprovalRules /> },
            { path: "audit", element: <AdminAudit /> },
            { path: "modules", element: <AdminModules /> },
            { path: "*", element: <NotFound /> },
          ],
        },
        { path: "account", element: <Account me={me} /> },
        { path: "settings/notifications", element: <NotificationPreferences /> },
        { path: "assistant/report", element: <ReportDraft /> },
        { path: "vitrin", element: <Showcase /> },
        { path: "*", element: <NotFound /> },
      ],
    },
  ]);
}

function Authenticated() {
  const me = useMe();
  const { setLocale } = useI18n();
  const mustChange = me.data?.must_change_password ?? false;
  const shell = useShell(me.isSuccess && !mustChange);
  const stored = me.data?.locale;
  useEffect(() => {
    if (!stored) return;
    const locale = stored.startsWith("en") ? "en" : "tr";
    setLocale(locale);
    rememberLocale(locale); // the login screen speaks it next time
  }, [stored, setLocale]);
  if (me.error instanceof ApiError && me.error.status === 401) return <Login />;
  if (mustChange) return <ForcedPasswordChange />;
  if (!me.data || !shell.data) {
    return (
      <div className="space-y-3 p-6" aria-busy>
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-40 w-full" />
      </div>
    );
  }
  return (
    <ProjectProvider projects={shell.data.projects} permissions={shell.data.permissions}>
      <RouterProvider router={routes(me.data, shell.data)} />
    </ProjectProvider>
  );
}

/** Mutations whose 401 means "wrong password", not an expired session. */
const SESSION_STAYS: unknown[] = [LOGIN, KEEP_SESSION];

/** Query client whose 401 answers (expired session) send the user back to the login form. */
export function createQueryClient(options?: ConstructorParameters<typeof QueryClient>[0]): QueryClient {
  const onError = (error: Error) => {
    if (error instanceof ApiError && error.status === 401) void client.resetQueries({ queryKey: ["me"] });
  };
  const client: QueryClient = new QueryClient({
    ...options,
    queryCache: new QueryCache({ onError: (error, query) => query.queryKey[0] !== "me" && onError(error) }),
    mutationCache: new MutationCache({
      onError: (error, _variables, _result, mutation) => !SESSION_STAYS.includes(mutation.options.mutationKey) && onError(error),
    }),
  });
  return client;
}

export function App({ client = createQueryClient() }: { client?: QueryClient }) {
  return (
    <QueryClientProvider client={client}>
      {window.location.pathname === "/reset-password" ? <ResetPassword /> : <Authenticated />}
    </QueryClientProvider>
  );
}
