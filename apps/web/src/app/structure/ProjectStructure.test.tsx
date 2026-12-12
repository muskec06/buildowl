import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ProjectProvider } from "@/app/project";
import { ToastProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import { ProjectStructure, treeRows } from "./ProjectStructure";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const ITEMS = [
  { id: "w2", parent_id: "w1", code: "1.1", name: "Örnek kalıp", unit: "m2", quantity: "1200.000", weight: "0.350000", cost_code_id: null, location_id: null },
  { id: "w1", parent_id: null, code: "1", name: "Örnek kaba yapı", unit: null, quantity: null, weight: null, cost_code_id: null, location_id: null },
];

type Call = { method: string; path: string; body?: unknown };

function serve() {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const url = new URL(request.url);
      const text = request.method === "GET" ? "" : await request.text();
      calls.push({ method: request.method, path: url.pathname, body: text ? JSON.parse(text) : undefined });
      if (url.pathname === "/api/v1/projects/p1/locations") return json([{ id: "l1", parent_id: null, code: "B", name: "B blok", kind: "blok", sort_order: 0 }]);
      if (url.pathname === "/api/v1/projects/p1/work-items" && request.method === "GET") return json(ITEMS);
      if (url.pathname === "/api/v1/projects/p1/work-items") return json({ ...ITEMS[0], id: "w3" }, 201);
      if (url.pathname === "/api/v1/work-items/w1") return json({ detail: { code: "in_use" } }, 409);
      return json([]);
    }),
  );
  return calls;
}

function renderIt(permissions: string[]) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <I18nProvider>
        <ToastProvider>
          <ProjectProvider projects={[{ id: "p1", code: "P-01", name: "Örnek Proje", permissions }]}>
            <MemoryRouter>
              <ProjectStructure />
            </MemoryRouter>
          </ProjectProvider>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("project structure", () => {
  it("orders a tree parent first", () => {
    expect(treeRows(ITEMS).map((r) => [r.row.code, r.depth])).toEqual([["1", 0], ["1.1", 1]]);
  });

  it("adds a work item with plan quantity and weight", async () => {
    const calls = serve();
    renderIt(["core.structure.write"]);
    const table = await screen.findByRole("table", { name: "İş kalemleri" });
    expect(within(table).getByText("1.200,000 m2")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "İş kalemi ekle" }));
    const dialog = await screen.findByRole("dialog");
    fireEvent.change(within(dialog).getByLabelText("Kod"), { target: { value: "1.2" } });
    fireEvent.change(within(dialog).getByLabelText("Ad"), { target: { value: "Örnek demir" } });
    fireEvent.change(within(dialog).getByLabelText(/Plan miktarı/), { target: { value: "12,5" } });
    fireEvent.change(within(dialog).getByLabelText(/Ağırlık/), { target: { value: "0.1234567" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Kaydet" }));
    expect(await within(dialog).findByText(/Sıfır veya pozitif sayı/)).toBeTruthy();
    fireEvent.change(within(dialog).getByLabelText(/Ağırlık/), { target: { value: "0,2" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(true));
    expect(calls.find((c) => c.method === "POST")!.body).toMatchObject({ code: "1.2", name: "Örnek demir", quantity: "12.5", weight: "0.2", parent_id: null });
  });

  it("explains why an item in use is not deleted", async () => {
    serve();
    renderIt(["core.structure.write"]);
    await screen.findByRole("table", { name: "İş kalemleri" });
    fireEvent.click(screen.getByRole("button", { name: "Sil — 1" }));
    expect(await screen.findByText(/Kullanılıyor/)).toBeTruthy();
  });

  it("is read-only without the permission", async () => {
    serve();
    renderIt([]);
    await screen.findByRole("table", { name: "Konumlar" });
    expect(screen.queryByRole("button", { name: "İş kalemi ekle" })).toBeNull();
  });
});
