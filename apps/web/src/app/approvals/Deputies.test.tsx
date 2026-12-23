import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ToastProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import { ProjectProvider } from "../project";
import { Deputies } from "./Deputies";

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const ROW = {
  id: "g1", user_id: "u1", user_name: "Örnek Müdür", delegate_id: "u2", delegate_name: "Örnek Vekil", starts_on: "2026-12-23",
  ends_on: "2026-12-30", note: null, state: "active", can_end: true,
};

function show(permissions: string[] = []) {
  const calls: { method: string; url: URL }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const url = new URL(request.url);
      calls.push({ method: request.method, url });
      if (request.method === "POST") return new Response(null, { status: 204 });
      if (url.pathname === "/api/v1/auth/me") return json({ id: "u1", locale: "tr" });
      if (url.pathname === "/api/v1/approvals/people") return json([{ id: "u1", name: "Örnek Müdür" }, { id: "u2", name: "Örnek Vekil" }]);
      return json([ROW, { ...ROW, id: "g2", state: "over", can_end: false }]);
    }),
  );
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <I18nProvider>
        <ToastProvider>
          <ProjectProvider projects={[]} permissions={permissions}>
            <MemoryRouter>
              <Deputies />
            </MemoryRouter>
          </ProjectProvider>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
  return calls;
}

afterEach(() => vi.unstubAllGlobals());

describe("approval deputies", () => {
  it("lists the caller's own and ends one after asking", async () => {
    const calls = show();
    const table = await screen.findByRole("table", { name: "Onay vekâleti" });
    expect(within(table).getByText("Geçerli")).toBeTruthy();
    expect(within(table).getAllByRole("button")).toHaveLength(1);
    expect(calls.find((c) => c.url.pathname.endsWith("/delegations"))!.url.searchParams.get("everyone")).toBe("false");
    fireEvent.click(within(table).getByRole("button", { name: "Bitir — Örnek Vekil" }));
    const dialog = await screen.findByRole("dialog");
    expect(dialog.textContent).toContain("Örnek Vekil artık Örnek Müdür adına onay veremez");
    fireEvent.click(within(dialog).getByRole("button", { name: "Bitir" }));
    await waitFor(() => expect(calls.some((c) => c.method === "POST" && c.url.pathname === "/api/v1/approvals/delegations/g1/end")).toBe(true));
  });

  it("requires a deputy and an end date; only managers choose the approver", async () => {
    const calls = show();
    const add = await screen.findByRole("button", { name: "Vekil seç" });
    await waitFor(() => expect((add as HTMLButtonElement).disabled).toBe(false));
    fireEvent.click(add);
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).queryByLabelText("Onaylayıcı")).toBeNull();
    fireEvent.click(within(dialog).getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(dialog.querySelectorAll('[aria-invalid="true"]').length).toBe(2));
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });

  it("shows everybody's to approval managers", async () => {
    const calls = show(["core.approvals.manage"]);
    await screen.findByRole("table", { name: "Onay vekâleti" });
    expect(calls.find((c) => c.url.pathname.endsWith("/delegations"))!.url.searchParams.get("everyone")).toBe("true");
  });
});
