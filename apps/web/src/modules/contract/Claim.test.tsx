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

const CALC = {
  gross: "100000.00", retention: "5000.00", overhead: "0.00", advance_offset: "0.00", barter: "0.00",
  stamp: "948.00", other: "0.00", total_deductions: "5948.00", net: "94052.00", vat: "18810.40",
  withholding: "0.00", payable: "112862.40",
};
const CLAIM = {
  ...CALC, id: "k1", project_id: "p1", contract_id: "c1", contract_number: "12", party_id: "f1", period_end: "2026-11-30", claim_no: "3", other_note: null,
  note: null, retention_manual: null, overhead_manual: null, advance_offset_manual: null, stamp_manual: null,
  vat_manual: null, withholding_manual: null, document_id: "d1", number_series: null, status: "draft",
  changed_at: "2026-12-09T09:00:00Z",
};
const DOCUMENT = {
  id: "d1", doc_type: "contract.claim", entity_id: "k1", project_id: "p1", number: null, status: "draft",
  status_note: null, tags: [], amount: null, created_by: null, submitted_by: null, submitted_at: null,
  approved_by: null, approved_at: null, updated_at: "2026-12-09T09:00:00Z", steps: [], actions: ["edit", "submit", "cancel", "comment"],
};

const PRINTOUT = {
  org_name: "Örnek İnşaat", project_code: "P-01", project_name: "Örnek Proje", prepared_by: "Deniz Örnek", approved_by: null, steps: [],
};

function serve({ card = 200 } = {}) {
  const calls: { method: string; path: string; search: string; body: unknown }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const url = new URL(request.url);
      const body = request.method === "GET" ? undefined : await request.json();
      calls.push({ method: request.method, path: url.pathname, search: url.search, body });
      if (url.pathname.endsWith("/claims/preview")) return json({ result: CALC, warnings: ["claim_period_duplicate"] });
      if (url.pathname === "/api/v1/contract/contracts/c1/claims") return json({ claim: { ...CLAIM, id: "k9" }, document: DOCUMENT, warnings: [] }, 201);
      if (url.pathname === "/api/v1/contract/claims") return json({ items: [CLAIM], next_cursor: null });
      if (url.pathname === "/api/v1/contract/claims/k1") return json({ claim: CLAIM, document: DOCUMENT, warnings: [] });
      if (url.pathname === "/api/v1/contract/contracts/c1") return json({ contract: { id: "c1", number: "12", party_id: "f1", amount: "250000.00", contract_date: null }, document: DOCUMENT, summary: {} });
      if (url.pathname === "/api/v1/documents/d1/printout") return json(PRINTOUT);
      if (url.pathname === "/api/v1/parties") return json([{ id: "f1", name: "Örnek Yapı", roles: [] }]);
      if (url.pathname === "/api/v1/parties/f1")
        return card === 200 ? json({ id: "f1", name: "Örnek Yapı", roles: [], tax_no: "1234567890", address: null }) : json({ code: "forbidden" }, card);
      return json([]);
    }),
  );
  return calls;
}

function renderAt(path: string) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <I18nProvider>
        <ToastProvider>
          <ProjectProvider projects={[{ id: "p1", code: "P-01", name: "Örnek Proje", permissions: ["contract.claim.write"] }]}>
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

afterEach(() => vi.unstubAllGlobals());

describe("claim form", () => {
  it("previews with the server calc and saves the same values", async () => {
    const calls = serve();
    renderAt("/contract/c1/claims/new");
    const preview = await screen.findByRole("complementary", { name: "Canlı hesap" });
    expect(within(preview).getByText(/Dönem sonu ve brüt tutar/)).toBeTruthy();

    fireEvent.change(screen.getByLabelText("Dönem sonu"), { target: { value: "30.11.2026" } });
    fireEvent.change(screen.getByLabelText("Brüt"), { target: { value: "100.000" } });
    await waitFor(() => expect(within(preview).getByText("112.862,40 ₺")).toBeTruthy());
    expect(within(preview).getByText("Bu dönem için başka hakediş var")).toBeTruthy();
    const previews = calls.filter((c) => c.path.endsWith("/preview"));
    expect(previews.at(-1)!.body).toMatchObject({ period_end: "2026-11-30", gross: "100000.00", barter: "0.00", retention_manual: null });

    fireEvent.click(screen.getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(calls.some((c) => c.method === "POST" && c.path === "/api/v1/contract/contracts/c1/claims")).toBe(true));
    const saved = calls.find((c) => c.path === "/api/v1/contract/contracts/c1/claims")!;
    expect(saved.body).toEqual(previews.at(-1)!.body);
  });

  it("previews an edited claim without counting it twice and patches only changes", async () => {
    const calls = serve();
    renderAt("/contract/claims/k1/edit");
    const gross = await screen.findByLabelText("Brüt");
    await waitFor(() => expect(calls.some((c) => c.path.endsWith("/preview"))).toBe(true));
    expect(calls.find((c) => c.path.endsWith("/preview"))!.search).toBe("?replaces=k1");
    fireEvent.change(gross, { target: { value: "120.000" } });
    fireEvent.click(screen.getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(calls.some((c) => c.method === "PATCH")).toBe(true));
    expect(calls.find((c) => c.method === "PATCH")).toMatchObject({ path: "/api/v1/contract/claims/k1", body: { gross: "120000.00" } });
  });
});

describe("claim detail", () => {
  it("shows the calculation and the document actions", async () => {
    serve();
    renderAt("/contract/claims/k1");
    expect(await screen.findByText(/^Hakediş — 12 — (Örnek Yapı — )?30\.11\.2026$/)).toBeTruthy();
    expect(screen.getByText("Ödenecek tutar")).toBeTruthy();
    expect(screen.getByText("112.862,40 ₺")).toBeTruthy();
    const toolbar = screen.getByRole("toolbar", { name: "Belge işlemleri" });
    expect(within(toolbar).getAllByRole("button").map((b) => b.textContent)).toEqual(["Düzenle", "Onaya gönder", "İptal et", "Yazdır"]);
  });

  it("prints the same figures, marked as not approved, and leaves the screen as it was", async () => {
    serve();
    const print = vi.fn();
    vi.stubGlobal("print", print);
    renderAt("/contract/claims/k1");
    fireEvent.click(await screen.findByRole("button", { name: "Yazdır" }));
    const sheet = await screen.findByTestId("print-sheet");
    await waitFor(() => expect(print).toHaveBeenCalledTimes(1));
    const paper = within(sheet);
    for (const text of ["Örnek İnşaat", "P-01 — Örnek Proje", "Örnek Yapı", "TASLAK: ONAYLANMAMIŞTIR", "112.862,40 ₺", "5.948,00 ₺", "Deniz Örnek"])
      expect(paper.getAllByText(text).length).toBeGreaterThan(0);
    expect(paper.getByText("Vergi no: 1234567890")).toBeTruthy();
    fireEvent(window, new Event("afterprint"));
    await waitFor(() => expect(screen.queryByTestId("print-sheet")).toBeNull());
  });

  it("prints without the company card when the user may not read it", async () => {
    serve({ card: 403 });
    vi.stubGlobal("print", vi.fn());
    renderAt("/contract/claims/k1");
    fireEvent.click(await screen.findByRole("button", { name: "Yazdır" }));
    const sheet = await screen.findByTestId("print-sheet");
    expect(within(sheet).getAllByText("Örnek Yapı").length).toBeGreaterThan(0);
    expect(within(sheet).queryByText(/Vergi no/)).toBeNull();
  });
});

describe("project claim list", () => {
  it("lists claims of the project with contract numbers and filters by period", async () => {
    const calls = serve();
    renderAt("/contract/claims");
    const table = await screen.findByRole("table", { name: "Hakedişler" });
    await waitFor(() => expect(within(table).getByText("112.862,40 ₺")).toBeTruthy());
    expect(within(table).getByRole("cell", { name: "12" })).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Dönem başı"), { target: { value: "01.11.2026" } });
    await waitFor(() =>
      expect(calls.some((c) => c.path === "/api/v1/contract/claims" && c.search.includes("period_from=2026-11-01"))).toBe(true),
    );
    expect(calls.find((c) => c.path === "/api/v1/contract/claims")!.search).toContain("project_id=p1");
  });
});
