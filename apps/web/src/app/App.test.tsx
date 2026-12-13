import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { DesignProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import { App, createQueryClient } from "./App";

type Routes = Record<string, () => Response>;

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const ME = { id: "u1", email: "kullanici@example.com", display_name: "Örnek Kullanıcı", totp_enabled: false };
const SHELL = {
  modules: ["contract"],
  menu: [{ module: "contract", key: "contract.menu", path: "/contract" }],
  projects: [{ id: "p1", code: "P-01", name: "Örnek Proje", permissions: ["contract.read"] }],
  document_types: [],
  widgets: [],
  permissions: [],
};

function mockApi(routes: Routes) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const url = new URL(input instanceof Request ? input.url : String(input));
    const handler = routes[url.pathname];
    return handler ? handler() : json({ detail: { code: "not_found" } }, 404);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function renderApp() {
  const client = createQueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <I18nProvider>
      <DesignProvider theme="light">
        <App client={client} />
      </DesignProvider>
    </I18nProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe("app shell", () => {
  it("shows the login form when the session is missing", async () => {
    mockApi({ "/api/v1/auth/me": () => json({ detail: { code: "not_authenticated" } }, 401) });
    renderApp();
    expect(await screen.findByRole("button", { name: "Giriş yap" })).toBeTruthy();
  });

  it("offers single sign-on when configured and shows a refused sign-in", async () => {
    window.history.pushState({}, "", "/contract?sso_error=oidc_domain");
    mockApi({
      "/api/v1/auth/me": () => json({ detail: { code: "not_authenticated" } }, 401),
      "/api/v1/auth/oidc/config": () => json({ enabled: true, label: "Örnek Kimlik" }),
    });
    renderApp();
    expect(await screen.findByRole("button", { name: "Örnek Kimlik ile giriş yap" })).toBeTruthy();
    expect(screen.getByRole("alert").textContent).toBe("Bu e-posta alan adıyla giriş izni yok");
    window.history.pushState({}, "", "/");
  });

  it("renders the menu from /shell, the unread badge and the command palette", async () => {
    mockApi({
      "/api/v1/auth/me": () => json(ME),
      "/api/v1/shell": () => json(SHELL),
      "/api/v1/notifications/unread-count": () => json({ unread: 3 }),
    });
    renderApp();
    expect(await screen.findByText("Hoş geldiniz, Örnek Kullanıcı")).toBeTruthy();
    const nav = screen.getByRole("navigation", { name: "Menü" });
    expect(nav.textContent).toContain("Sözleşmeler");
    await waitFor(() => expect(screen.getByText("3")).toBeTruthy());

    fireEvent.keyDown(window, { key: "k", ctrlKey: true });
    const input = await screen.findByRole("combobox");
    fireEvent.change(input, { target: { value: "sözleş" } });
    expect(screen.getAllByRole("option").map((o) => o.textContent)).toEqual(["Sözleşmeler"]);
    fireEvent.keyDown(input, { key: "Enter" });
    await waitFor(() => expect(window.location.pathname).toBe("/contract"));
  });

  it("returns to the login form when a later request answers 401", async () => {
    let expired = false;
    mockApi({
      "/api/v1/auth/me": () => (expired ? json({ detail: { code: "not_authenticated" } }, 401) : json(ME)),
      "/api/v1/shell": () => json(SHELL),
      "/api/v1/notifications/unread-count": () => json({ unread: 0 }),
      "/api/v1/notifications": () => {
        expired = true;
        return json({ detail: { code: "not_authenticated" } }, 401);
      },
    });
    renderApp();
    fireEvent.click(await screen.findByRole("button", { name: "Bildirimler" }));
    expect(await screen.findByRole("button", { name: "Giriş yap" })).toBeTruthy();
  });
});
