import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ProjectProvider } from "@/app/project";
import { ToastProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import { AdminIndex, AdminLayout } from "./AdminLayout";
import { AdminProjects } from "./Projects";
import { makePassword } from "./UserDialog";
import { AdminUsers } from "./Users";

const json = (body: unknown, status = 200) =>
  new Response(status === 204 ? null : JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const base = { is_active: true, totp_enabled: false, locked: false, has_password: true, last_login_at: null, project_roles: [] };
const USERS = [
  { ...base, id: "u1", email: "yonetici@example.com", display_name: "Örnek Yönetici", roles: ["admin"] },
  { ...base, id: "u2", email: "santiye@example.com", display_name: "Örnek Şantiye", roles: [], project_roles: [{ project_id: "p1", role: "site" }], locked: true, totp_enabled: true },
];
const PROJECTS = [
  { id: "p1", code: "P001", name: "Örnek Proje", is_active: true },
  { id: "p2", code: "P002", name: "Örnek biten", is_active: false },
];
type Call = { method: string; path: string; body: unknown };

function serve(answers: Record<string, () => Response> = {}) {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const path = new URL(request.url).pathname;
      const text = request.method === "GET" ? "" : await request.text();
      calls.push({ method: request.method, path, body: text ? JSON.parse(text) : undefined });
      const answer = answers[`${request.method} ${path}`];
      if (answer) return answer();
      if (path === "/api/v1/auth/me") return json({ id: "u1" });
      if (path === "/api/v1/admin/roles") return json([{ code: "admin", name: "Yönetici" }, { code: "ozel", name: "Örnek özel rol" }, { code: "site", name: "Şantiye" }]);
      if (path === "/api/v1/admin/projects") return json(PROJECTS);
      if (path === "/api/v1/admin/users") return json(USERS);
      return json({});
    }),
  );
  return calls;
}

function renderAt(path: string, permissions = ["core.users.manage", "core.projects.manage"]) {
  const router = createMemoryRouter(
    [{ path: "/admin", element: <AdminLayout />, children: [{ index: true, element: <AdminIndex /> }, { path: "users", element: <AdminUsers /> }, { path: "projects", element: <AdminProjects /> }] }],
    { initialEntries: [path] },
  );
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <I18nProvider>
        <ToastProvider>
          <ProjectProvider projects={[]} permissions={permissions}>
            <RouterProvider router={router} />
          </ProjectProvider>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
  return router;
}

const open = async (name: string) => {
  fireEvent.click(await screen.findByText(name));
  return screen.findByRole("dialog");
};

afterEach(() => vi.unstubAllGlobals());

describe("administration", () => {
  it("opens the first section the user may see", async () => {
    serve();
    const router = renderAt("/admin", ["core.projects.manage"]);
    await waitFor(() => expect(router.state.location.pathname).toBe("/admin/projects"));
    expect(screen.queryByRole("link", { name: "Kullanıcılar" })).toBeNull();
  });

  it("adds a user with an organization role and a project role", async () => {
    const calls = serve({ "POST /api/v1/admin/users": () => json(USERS[1], 201) });
    renderAt("/admin/users");
    expect(await screen.findByText("P001: Şantiye")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Kullanıcı ekle" }));
    const dialog = await screen.findByRole("dialog");
    fireEvent.change(within(dialog).getByLabelText("Ad soyad"), { target: { value: " Örnek Yeni " } });
    fireEvent.change(within(dialog).getByLabelText("E-posta"), { target: { value: "yeni@example.com" } });
    fireEvent.change(within(dialog).getByLabelText("İlk parola"), { target: { value: "kisa" } });
    fireEvent.click(await within(dialog).findByLabelText("Örnek özel rol"));
    fireEvent.click(within(dialog).getByRole("button", { name: "Proje rolü ekle" }));
    fireEvent.click(within(dialog).getByRole("button", { name: "Kaydet" }));
    expect(await within(dialog).findByText("Parola en az 10 karakter olmalı")).toBeTruthy();
    fireEvent.click(within(dialog).getByRole("button", { name: "Parola üret" }));
    fireEvent.click(within(dialog).getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    const body = calls.find((c) => c.method === "POST")!.body as { password: string };
    expect(body).toMatchObject({ display_name: "Örnek Yeni", email: "yeni@example.com", roles: ["ozel"], project_roles: [{ project_id: "p1" }] });
    expect(body.password).toMatch(/^(\w{4}-){3}\w{4}$/);
  });

  it("shows a refused e-mail at its field", async () => {
    serve({ "PATCH /api/v1/admin/users/u2": () => json({ detail: { code: "duplicate_email" } }, 409) });
    renderAt("/admin/users");
    const dialog = await open("Örnek Şantiye");
    fireEvent.click(within(dialog).getByRole("button", { name: "Kaydet" }));
    expect(await within(dialog).findByText("Bu e-postayla bir kullanıcı var")).toBeTruthy();
    expect(within(dialog).getByLabelText("E-posta").getAttribute("aria-invalid")).toBe("true");
  });

  it("asks before closing an account and unlocks at once", async () => {
    const calls = serve();
    renderAt("/admin/users");
    const dialog = await open("Örnek Şantiye");
    fireEvent.click(within(dialog).getByRole("button", { name: "Kilidi aç" }));
    await waitFor(() => expect(calls.some((c) => c.path === "/api/v1/admin/users/u2/unlock")).toBe(true));
    fireEvent.click(await within(dialog).findByRole("button", { name: "Hesabı kapat" }));
    expect(within(dialog).getByText(/açık oturumları kapanır/)).toBeTruthy();
    expect(calls.some((c) => c.method === "PATCH")).toBe(false);
    fireEvent.click(within(dialog).getByRole("button", { name: "Hesabı kapat" }));
    await waitFor(() => expect(calls.find((c) => c.method === "PATCH")?.body).toEqual({ is_active: false }));
  });

  it("offers no account actions on the own account", async () => {
    serve();
    renderAt("/admin/users");
    const dialog = await open("Örnek Yönetici");
    expect(await within(dialog).findByText(/Kendi hesabınız/)).toBeTruthy();
    expect(within(dialog).queryByRole("button", { name: "Hesabı kapat" })).toBeNull();
  });

  it("closes a project", async () => {
    const calls = serve();
    renderAt("/admin/projects");
    fireEvent.click(await screen.findByRole("button", { name: "Düzenle — P001" }));
    const dialog = await screen.findByRole("dialog");
    fireEvent.click(within(dialog).getByLabelText("Proje açık"));
    fireEvent.click(within(dialog).getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(calls.find((c) => c.method === "PATCH")?.body).toEqual({ code: "P001", name: "Örnek Proje", is_active: false }));
  });

  it("makes passwords without look-alike characters", () => {
    const made = new Set(Array.from({ length: 50 }, makePassword));
    expect(made.size).toBe(50);
    for (const p of made) expect(p).not.toMatch(/[0O1lIio]/);
  });
});
