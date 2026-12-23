import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ProjectProvider } from "@/app/project";
import { ToastProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import { treeOrder } from "./parts";
import CostRoutes from "./routes";
import { CostSummary } from "./widgets";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const document = (status: string, type: string, number: string | null = null) => ({
  id: "d1", doc_type: type, entity_id: "x", project_id: "p1", number, status, status_note: null, tags: [],
  amount: null, created_by: null, submitted_by: null, submitted_at: null, approved_by: null, approved_at: null,
  updated_at: "2026-12-11T09:00:00Z", steps: [], actions: status === "draft" ? ["edit", "submit", "cancel", "comment"] : ["comment"],
});
const CODES = [
  { id: "c1", parent_id: null, code: "01", name: "İnşaat" },
  { id: "c2", parent_id: "c1", code: "01.1", name: "Kaba yapı" },
  { id: "c3", parent_id: null, code: "02", name: "Mekanik" },
];
const fig = (budget: string, forecast: string, variance: string) => ({
  budget, commitment: "100.00", actual: "40.00", remaining: "60.00", uncommitted: "0.00", forecast, variance, paid: "12.00",
});
const SUMMARY = {
  project_id: "p1", budget_id: "b1",
  rows: [
    { cost_code_id: "c1", parent_id: null, code: "01", name: "İnşaat", own: fig("0.00", "0.00", "0.00"), total: fig("90.00", "100.00", "-10.00") },
    { cost_code_id: "c2", parent_id: "c1", code: "01.1", name: "Kaba yapı", own: fig("90.00", "100.00", "-10.00"), total: fig("90.00", "100.00", "-10.00") },
  ],
  unassigned: fig("0.00", "50.00", "-50.00"),
  totals: fig("90.00", "150.00", "-60.00"),
  sources: [
    { kind: "purchase_order", id: "o1", number: "SPR-2026-0001", party_id: "f1", cost_code_ids: ["c2"], commitment: "100.00", actual: "40.00", paid: "12.00" },
  ],
  mismatches: [{ code: "01", name: "İnşaat", commitment: "80.00", overlap: "70.00", budget_codes: [{ code: "01.1", name: "Kaba yapı" }] }],
};
const BUDGET = {
  budget: { id: "b1", project_id: "p1", revision_of: null, description: "İlk bütçe", document_id: "d1", number_series: "BTC-2026-0001",
            status: "approved", total: "150.00", changed_at: "2026-12-11T09:00:00Z" },
  document: document("approved", "cost.budget", "BTC-2026-0001"),
  lines: [{ id: "l1", cost_code_id: "c2", amount: "100.00", note: null }, { id: "l2", cost_code_id: "c3", amount: "50.00", note: null }],
  rollup: [{ cost_code_id: "c2", own: "100.00", total: "100.00" }, { cost_code_id: "c1", own: "0.00", total: "100.00" },
           { cost_code_id: "c3", own: "50.00", total: "50.00" }],
};
const EXPENSE = {
  id: "e1", project_id: "p1", expense_date: "2026-12-10", cost_code_id: "c2", party_id: null, description: "Ruhsat harcı",
  net: "250.10", vat_rate: "0.200000", vat: "50.02", gross: "300.12", reference: null, document_id: "d1",
  number_series: null, status: "draft", changed_at: "2026-12-11T09:00:00Z",
};

const SHEET = {
  sheet: "Örnek Bütçe", total: "300.00", file_total: "310.00",
  rows: [
    { line: 2, code: "01", name: "Örnek", cost_code_id: "c1", amount: "300.00", state: "subtotal" },
    { line: 3, code: "01.1", name: "Örnek", cost_code_id: "c2", amount: "300.00", state: "ok" },
    { line: 4, code: "9", name: "Bilinmeyen", cost_code_id: null, amount: "10.00", state: "code_unknown" },
  ],
};

function serve({ current = true } = {}) {
  const calls: { method: string; path: string; body: unknown }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const url = new URL(request.url);
      if (url.pathname === "/api/v1/cost/budgets/read-xlsx") return json(SHEET);
      const text = request.method === "GET" ? "" : await request.text();
      calls.push({ method: request.method, path: url.pathname, body: text ? JSON.parse(text) : undefined });
      if (url.pathname === "/api/v1/parties") return json([{ id: "f1", name: "Örnek Tedarikçi A" }]);
      if (url.pathname === "/api/v1/cost-codes") return json(CODES);
      if (url.pathname === "/api/v1/cost/summary") return json(SUMMARY);
      if (url.pathname === "/api/v1/cost/budget") return json(current ? BUDGET : null);
      if (url.pathname === "/api/v1/cost/budgets" && request.method === "GET") return json([BUDGET.budget]);
      if (url.pathname === "/api/v1/cost/budgets" && request.method === "POST")
        return json({ ...BUDGET, budget: { ...BUDGET.budget, id: "b2" } }, 201);
      if (url.pathname === "/api/v1/cost/budgets/b1") return json(BUDGET);
      if (url.pathname === "/api/v1/cost/expenses" && request.method === "GET") return json({ items: [EXPENSE], next_cursor: null });
      if (url.pathname === "/api/v1/cost/expenses/e1")
        return json({ expense: EXPENSE, document: document("draft", "cost.expense") });
      return json([]);
    }),
  );
  return calls;
}

const WRITER = ["cost.read", "cost.budget.write", "cost.expense.write"];

function renderAt(path: string, permissions = WRITER) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <I18nProvider>
        <ToastProvider>
          <ProjectProvider projects={[{ id: "p1", code: "P-01", name: "Örnek Proje", permissions }]}>
            <MemoryRouter initialEntries={[path]}>
              <Routes>
                <Route path="/cost/*" element={<CostRoutes />} />
                <Route path="*" element={<p>other page</p>} />
              </Routes>
            </MemoryRouter>
          </ProjectProvider>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("tree order", () => {
  it("puts children under their parent", () => {
    const shuffled = [CODES[2]!, CODES[1]!, CODES[0]!];
    expect(treeOrder(shuffled).map((c) => [c.code, c.depth])).toEqual([["01", 0], ["01.1", 1], ["02", 0]]);
  });
});

describe("cost summary", () => {
  it("shows figures per cost code, unassigned and total rows, and commitments", async () => {
    serve();
    renderAt("/cost");
    const table = await screen.findByRole("table", { name: "Gider türüne göre" });
    const rows = within(table).getAllByRole("row");
    expect(rows.map((r) => r.textContent?.slice(0, 12))).toEqual(
      expect.arrayContaining([expect.stringContaining("01 İnşaat"), expect.stringContaining("01.1 Kaba")]),
    );
    expect(within(table).getByText("Gider türü yok")).toBeTruthy();
    expect(within(table).getByText("Toplam")).toBeTruthy();
    const sources = screen.getByRole("table", { name: "Taahhütler" });
    expect(within(sources).getByRole("link", { name: "SPR-2026-0001" }).getAttribute("href")).toBe("/procurement/orders/o1");
    await waitFor(() => expect(within(sources).getByText("Örnek Tedarikçi A")).toBeTruthy());
    expect(screen.getAllByText("Sapma")).toHaveLength(2); // stat and column
    expect(screen.getByRole("link", { name: /Excel/ }).getAttribute("href")).toBe("/api/v1/cost/summary.xlsx?project_id=p1&lang=tr");
  });

  it("points at a contract and its budget on different levels", async () => {
    serve();
    renderAt("/cost");
    const hint = await screen.findByTestId("mismatches");
    expect(hint.textContent).toContain("01 İnşaat: taahhüt burada, bütçe 01.1 üzerinde");
    expect(hint.textContent).toContain("70,00");
  });

  it("shows no hint on a budget without one", async () => {
    serve();
    renderAt("/cost/budgets/b1");
    await screen.findByText("İlk bütçe");
    expect(screen.queryByTestId("mismatches")).toBeNull();
  });

  it("shows the totals on the dashboard tile", async () => {
    serve();
    render(
      <QueryClientProvider client={new QueryClient()}>
        <I18nProvider>
          <MemoryRouter>
            <CostSummary projectId="p1" basis="approved" today="2026-12-11" />
          </MemoryRouter>
        </I18nProvider>
      </QueryClientProvider>,
    );
    expect(await screen.findByText("Bitiş tahmini")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Maliyet ayrıntısı" }).getAttribute("href")).toBe("/cost");
  });
});

describe("budgets", () => {
  it("lists budgets and hides the new button for readers", async () => {
    serve();
    renderAt("/cost/budgets", ["cost.read"]);
    expect((await screen.findByRole("link", { name: "Excel" })).getAttribute("href")).toContain("/api/v1/cost/export/budgets.xlsx?project_id=p1");
    const table = await screen.findByRole("table", { name: "Bütçeler" });
    await waitFor(() => expect(within(table).getByText("BTC-2026-0001")).toBeTruthy());
    expect(screen.queryByRole("button", { name: "Yeni bütçe" })).toBeNull();
  });

  it("starts a revision from the current budget", async () => {
    const calls = serve();
    renderAt("/cost/budgets/new");
    expect(await screen.findByText(/BTC-2026-0001 yerine geçer/)).toBeTruthy();
    const input = await screen.findByLabelText("Tutar 01.1");
    await waitFor(() => expect((input as HTMLInputElement).value).not.toBe(""));
    fireEvent.change(input, { target: { value: "120" } });
    fireEvent.blur(input);
    fireEvent.click(screen.getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(true));
    const post = calls.find((c) => c.method === "POST")!;
    expect(post.body).toMatchObject({
      project_id: "p1", revision_of: "b1",
      lines: expect.arrayContaining([{ cost_code_id: "c2", amount: "120.00" }, { cost_code_id: "c3", amount: "50.00" }]),
    });
  });

  it("takes the amounts of an Excel file after showing what cannot be used", async () => {
    const calls = serve();
    renderAt("/cost/budgets/new");
    const input = await screen.findByLabelText("Tutar 01.1");
    fireEvent.change(screen.getByLabelText("Excel'den al"), { target: { files: [new File(["x"], "butce.xlsx")] } });
    const preview = await screen.findByRole("region", { name: "Excel önizlemesi" });
    expect(within(preview).getByText("9 Bilinmeyen")).toBeTruthy();
    expect(within(preview).getByText("Bu kodda gider türü yok")).toBeTruthy();
    expect(within(preview).getByRole("alert").textContent).toContain("310,00 ₺");
    fireEvent.click(within(preview).getByRole("button", { name: "Tutarları forma aktar" }));
    expect((input as HTMLInputElement).value).toBe("300,00");
    fireEvent.click(screen.getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(true));
    expect(calls.find((c) => c.method === "POST")!.body).toMatchObject({ lines: [{ cost_code_id: "c2", amount: "300.00" }] });
  });

  it("asks for at least one amount", async () => {
    const calls = serve({ current: false });
    renderAt("/cost/budgets/new");
    fireEvent.click(await screen.findByRole("button", { name: "Kaydet" }));
    expect(await screen.findByText("En az bir gider türüne tutar girin")).toBeTruthy();
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });

  it("shows amounts with sub-code totals", async () => {
    serve();
    renderAt("/cost/budgets/b1");
    const table = await screen.findByRole("table", { name: "Gider türü tutarları" });
    await waitFor(() => expect(within(table).getByText(/01\.1 Kaba yapı/)).toBeTruthy());
    expect(within(table).getAllByRole("row")).toHaveLength(4);
  });
});

describe("expenses", () => {
  it("lists expenses with their VAT-included amount", async () => {
    serve();
    renderAt("/cost/expenses");
    const table = await screen.findByRole("table", { name: "Sözleşmesiz giderler" });
    await waitFor(() => expect(within(table).getByText("Ruhsat harcı")).toBeTruthy());
    expect(screen.getByRole("button", { name: "Yeni gider" })).toBeTruthy();
  });

  it("requires date, cost code and amount", async () => {
    const calls = serve();
    renderAt("/cost/expenses/new");
    fireEvent.click(await screen.findByRole("button", { name: "Kaydet" }));
    expect((await screen.findAllByText("Bu alan zorunlu")).length).toBeGreaterThanOrEqual(3);
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });

  it("saves a draft with a PATCH", async () => {
    const calls = serve();
    renderAt("/cost/expenses/e1/edit");
    const net = await screen.findByLabelText("Tutar (KDV hariç)");
    fireEvent.change(net, { target: { value: "300" } });
    fireEvent.blur(net);
    fireEvent.click(screen.getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(calls.some((c) => c.method === "PATCH")).toBe(true));
    expect(calls.find((c) => c.method === "PATCH")!.body).toMatchObject({
      net: "300.00", vat_rate: "0.20", party_id: null, cost_code_id: "c2", description: "Ruhsat harcı",
    });
  });
});
