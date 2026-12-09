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

const CONTRACT = {
  id: "c1",
  project_id: "p1",
  number: "12",
  party_id: "f1",
  unit_id: "u1",
  contract_date: "2026-01-15",
  site_handover_date: null,
  end_date: "2027-03-31",
  amount: "12450000.00",
  extra_work: "0.00",
  advance: "0.00",
  barter_amount: "0.00",
  special_terms: null,
  retention_rate: null,
  overhead_rate: null,
  vat_rate: null,
  withholding_rate: null,
  stamp_rate: null,
  document_id: "d1",
  number_series: null,
  status: "draft",
  changed_at: "2026-12-09T09:00:00Z",
};

const SUMMARY = Object.fromEntries(
  ["current_amount", "total_gross", "remaining", "total_retention", "total_overhead", "total_stamp", "total_other", "other_deductions", "advance_paid", "advance_offset", "remaining_advance", "barter_deducted", "remaining_barter", "total_payable", "claim_payments", "remaining_debt"].map((k) => [k, "100.00"]),
);

function serve(routes: Record<string, () => Response>) {
  const seen: URL[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const url = new URL(request.url);
      seen.push(url);
      return routes[url.pathname]?.() ?? json([]);
    }),
  );
  return seen;
}

function renderAt(path: string) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <I18nProvider>
        <ToastProvider>
          <ProjectProvider projects={[{ id: "p1", code: "P-01", name: "Örnek Proje", permissions: ["contract.read", "contract.write"] }]}>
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

const REFERENCE = {
  "/api/v1/parties": () => json([{ id: "f1", name: "Örnek Taşeron 1", roles: [] }]),
  "/api/v1/cost-codes": () => json([{ id: "u1", parent_id: null, code: "INS", name: "İnşaat" }]),
};

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe("contract list", () => {
  it("lists contracts of the selected project with names resolved", async () => {
    localStorage.setItem("buildowl.project", "p1");
    const seen = serve({ ...REFERENCE, "/api/v1/contract/contracts": () => json({ items: [CONTRACT], next_cursor: null }) });
    renderAt("/contract");
    const table = await screen.findByRole("table", { name: "Sözleşmeler" });
    await waitFor(() => expect(within(table).getByText("Örnek Taşeron 1")).toBeTruthy());
    expect(within(table).getByText("İnşaat")).toBeTruthy();
    expect(within(table).getByText("12.450.000,00 ₺")).toBeTruthy();
    const listCall = seen.find((u) => u.pathname === "/api/v1/contract/contracts")!;
    expect(listCall.searchParams.get("project_id")).toBe("p1");

    // Excel export carries the view: server filters, visible columns, sort, text filter.
    fireEvent.click(within(table).getByRole("button", { name: /Sözleşme bedeli/ }));
    fireEvent.change(screen.getByPlaceholderText("Listede ara"), { target: { value: "taşeron" } });
    const href = screen.getByRole("link", { name: "Excel" }).getAttribute("href")!;
    const url = new URL(href, "http://x");
    expect(url.pathname).toBe("/api/v1/contract/export/contracts.xlsx");
    expect(url.searchParams.get("project_id")).toBe("p1");
    expect(url.searchParams.getAll("columns")).toEqual([
      "number", "party", "unit", "contract_date", "end_date", "amount", "number_series", "status",
    ]);
    expect(url.searchParams.getAll("sort")).toEqual(["amount"]);
    expect(url.searchParams.get("lang")).toBe("tr");
    expect(url.searchParams.get("q")).toBe("taşeron");
  });

  it("drops the amount column for users without amount permission", async () => {
    serve({ ...REFERENCE, "/api/v1/contract/contracts": () => json({ items: [{ ...CONTRACT, amount: null }], next_cursor: null }) });
    renderAt("/contract");
    const table = await screen.findByRole("table", { name: "Sözleşmeler" });
    await waitFor(() => expect(within(table).getByText("12")).toBeTruthy());
    expect(within(table).queryByRole("columnheader", { name: /Sözleşme bedeli/ })).toBeNull();
  });
});

describe("contract detail", () => {
  it("shows header, summary, warnings and claims", async () => {
    serve({
      ...REFERENCE,
      "/api/v1/contract/contracts/c1": () =>
        json({
          contract: CONTRACT,
          document: {
            id: "d1", doc_type: "contract.contract", entity_id: "c1", project_id: "p1", number: null, status: "draft",
            status_note: null, tags: [], amount: null, created_by: null, submitted_by: null, submitted_at: null,
            approved_by: null, approved_at: null, updated_at: "2026-12-09T09:00:00Z", steps: [], actions: ["edit", "submit", "cancel", "comment"],
          },
          summary: { contract_id: "c1", completion: "0.25", duration_status: "overdue", warnings: ["claims_exceed_contract"], ...SUMMARY },
        }),
      "/api/v1/contract/claims": () =>
        json({ items: [{ id: "k1", period_end: "2026-11-30", claim_no: "3", number_series: "HAK-2026-0003", gross: "100.00", total_deductions: "10.00", payable: "90.00", status: "approved" }], next_cursor: null }),
    });
    renderAt("/contract/c1");
    expect(await screen.findByText("Sözleşme — 12 — Örnek Taşeron 1")).toBeTruthy();
    expect(screen.getByText("Süre aşıldı")).toBeTruthy();
    expect(screen.getByText("Hakedişler sözleşme bedelini aşıyor")).toBeTruthy();
    expect(screen.getByText("%25,00")).toBeTruthy();
    const toolbar = screen.getByRole("toolbar", { name: "Belge işlemleri" });
    expect(within(toolbar).getAllByRole("button").map((b) => b.textContent)).toEqual(["Düzenle", "Onaya gönder", "İptal et"]);
    expect(await screen.findByText("HAK-2026-0003")).toBeTruthy();
    expect(screen.getByRole("complementary", { name: "Bağlam" })).toBeTruthy();
  });
});
