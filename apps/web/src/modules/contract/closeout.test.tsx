import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ProjectProvider } from "@/app/project";
import { ToastProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import ContractRoutes from "./routes";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const DOC = {
  id: "d1", doc_type: "contract.contract", entity_id: "c1", project_id: "p1", number: "SOZ-2026-0001",
  status: "approved", status_note: null, tags: [], amount: null, created_by: null, submitted_by: null,
  submitted_at: null, approved_by: null, approved_at: null, updated_at: "2026-12-09T09:00:00Z", steps: [],
  actions: ["comment"],
};
const CONTRACT = {
  id: "c1", project_id: "p1", number: "12", party_id: "f1", unit_id: null, contract_date: "2026-01-15",
  site_handover_date: null, end_date: null, amount: "1000.00", extra_work: "0.00", advance: "0.00",
  barter_amount: "0.00", special_terms: null, retention_rate: null, overhead_rate: null, vat_rate: null,
  withholding_rate: null, stamp_rate: null, document_id: "d1", number_series: "SOZ-2026-0001",
  status: "approved", changed_at: "2026-12-09T09:00:00Z",
};
const FIGS = ["current_amount", "total_gross", "unbilled", "total_retention", "retention_released", "retention_held",
  "remaining_advance", "remaining_barter", "total_payable", "claim_payments", "remaining_debt", "release_payments",
  "release_debt", "balance"];
const ACCOUNT = {
  id: "fa1", contract_id: "c1", account_date: "2026-12-12", note: null, document_id: "d3", number_series: "KHS-2026-0001",
  status: "approved", notes: ["advance_open"], ...Object.fromEntries(FIGS.map((k) => [k, "10.00"])), balance: "1234.50",
};
const EXTRA = { id: "e1", contract_id: "c1", order_date: "2026-12-01", amount: "-250.00", description: "Örnek iş azalışı",
  document_id: "d2", number_series: "EKI-2026-0001", status: "approved" };

function closeout(over: object = {}) {
  return { contract_id: "c1", extra_works: [EXTRA], releases: [], final_account: null,
    totals: { extra_work: "-250.00", releasable: "40.00" }, closed: false, ...over };
}

const SUMMARY = Object.fromEntries(
  ["current_amount", "total_gross", "remaining", "total_retention", "total_overhead", "total_stamp", "total_other",
    "other_deductions", "advance_paid", "advance_offset", "remaining_advance", "barter_deducted", "remaining_barter",
    "total_payable", "claim_payments", "remaining_debt"].map((k) => [k, "1.00"]),
);

type Handler = (req: Request) => Response | Promise<Response>;
function serve(routes: Record<string, Handler>) {
  const seen: { method: string; path: string; body: unknown }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const url = new URL(request.url);
      const text = request.method === "GET" ? "" : await request.clone().text();
      seen.push({ method: request.method, path: url.pathname, body: text ? JSON.parse(text) : null });
      const handler = routes[`${request.method} ${url.pathname}`];
      if (handler) return handler(request);
      return json(url.pathname.startsWith("/api/v1/documents/") ? [] : { items: [], next_cursor: null });
    }),
  );
  return seen;
}

const BASE = {
  "GET /api/v1/parties": () => json([{ id: "f1", name: "Örnek Taşeron 1", roles: [] }]),
  "GET /api/v1/cost-codes": () => json([]),
  "GET /api/v1/contract/contracts/c1": () =>
    json({ contract: CONTRACT, document: DOC, summary: { contract_id: "c1", completion: "0", duration_status: null, warnings: [], ...SUMMARY } }),
};

function renderAt(path: string) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <I18nProvider>
        <ToastProvider>
          <ProjectProvider
            projects={[{ id: "p1", code: "P-01", name: "Örnek Proje", permissions: ["contract.read", "contract.write", "contract.claim.write"] }]}
          >
            <MemoryRouter initialEntries={[path]}>
              <Routes>
                <Route path="/contract/*" element={<ContractRoutes />} />
              </Routes>
            </MemoryRouter>
          </ProjectProvider>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe("contract closeout", () => {
  it("lists orders and the final account; a closed contract offers only releases", async () => {
    serve({ ...BASE, "GET /api/v1/contract/contracts/c1/closeout": () => json(closeout({ final_account: ACCOUNT, closed: true })) });
    renderAt("/contract/c1");
    const section = await screen.findByRole("region", { name: "Kapanış" });
    expect(within(section).getByText("Kapandı")).toBeTruthy();
    expect(within(section).getByText("EKI-2026-0001")).toBeTruthy();
    expect(within(section).getByText("−250,00 ₺")).toBeTruthy();
    expect(within(section).getByText("1.234,50 ₺")).toBeTruthy();
    expect(within(section).getByText("Mahsup edilmemiş avans var")).toBeTruthy();
    const buttons = within(section).getAllByRole("button").map((b) => b.textContent);
    expect(buttons).toEqual(["Teminat iadesi"]);
    expect(screen.queryByRole("button", { name: "Hakediş ekle" })).toBeNull();
  });

  it("creates a negative extra work order", async () => {
    const seen = serve({
      ...BASE,
      "GET /api/v1/contract/contracts/c1/closeout": () => json(closeout({ extra_works: [] })),
      "POST /api/v1/contract/contracts/c1/extra-works": () => json(closeout(), 201),
    });
    renderAt("/contract/c1");
    const section = await screen.findByRole("region", { name: "Kapanış" });
    fireEvent.click(within(section).getByRole("button", { name: "Ek iş emri" }));
    const dialog = await screen.findByRole("dialog");
    fireEvent.change(within(dialog).getByLabelText("Tutar"), { target: { value: "-250" } });
    fireEvent.change(within(dialog).getByLabelText("İşin tanımı"), { target: { value: "Örnek iş azalışı" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(seen.some((s) => s.method === "POST")).toBe(true));
    const post = seen.find((s) => s.method === "POST")!;
    expect(post.path).toBe("/api/v1/contract/contracts/c1/extra-works");
    expect(post.body).toMatchObject({ amount: "-250.00", description: "Örnek iş azalışı" });
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("shows a server refusal in the release dialog", async () => {
    serve({
      ...BASE,
      "GET /api/v1/contract/contracts/c1/closeout": () => json(closeout()),
      "POST /api/v1/contract/contracts/c1/retention-releases": () =>
        json({ detail: { code: "contract_release_exceeds", message: "x" } }, 409),
    });
    renderAt("/contract/c1");
    const section = await screen.findByRole("region", { name: "Kapanış" });
    fireEvent.click(within(section).getByRole("button", { name: "Teminat iadesi" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText(/İade edilebilir teminat: 40.00/)).toBeTruthy();
    fireEvent.change(within(dialog).getByLabelText("Tutar"), { target: { value: "50" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Kaydet" }));
    expect(await within(dialog).findByText("İade, kesilen teminattan kalan tutarı aşıyor")).toBeTruthy();
  });

  it("opens a record page that submits through its own endpoint", async () => {
    const seen = serve({
      ...BASE,
      "GET /api/v1/contract/closeout-records/e1": () =>
        json({
          record: { kind: "contract.extra_work", contract_id: "c1", contract_number: "12", party_id: "f1", extra_work: { ...EXTRA, status: "draft", number_series: null } },
          document: { ...DOC, id: "d2", doc_type: "contract.extra_work", entity_id: "e1", number: null, status: "draft", actions: ["submit", "cancel"] },
        }),
      "POST /api/v1/contract/extra-works/e1/submit": () => json({ ...DOC, id: "d2", status: "pending" }),
    });
    renderAt("/contract/closeout/e1");
    expect(await screen.findByText("Ek iş emri — Sözleşme 12 — Örnek Taşeron 1")).toBeTruthy();
    expect(screen.getByText("Örnek iş azalışı")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Onaya gönder" }));
    await waitFor(() => expect(seen.some((s) => s.path === "/api/v1/contract/extra-works/e1/submit")).toBe(true));
  });
});
