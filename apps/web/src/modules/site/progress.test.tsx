import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ProjectProvider } from "@/app/project";
import { ToastProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import { compareDecimal, decimalInput, percentRatio, quantityPercent } from "./progress";
import SiteRoutes from "./routes";
import { SiteProgress } from "./widgets";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const DETAIL = {
  report: {
    id: "r1", project_id: "p1", report_date: "2026-12-10", weather: null, temp_min: null, temp_max: null, work_done: null,
    obstacles: null, note: null, headcount: 0, equipment_count: 0, document_id: "d1", number_series: null, status: "draft",
    changed_at: "2026-12-12T09:00:00Z",
  },
  document: {
    id: "d1", doc_type: "site.daily_report", entity_id: "r1", project_id: "p1", number: null, status: "draft", status_note: null,
    tags: [], amount: null, created_by: null, submitted_by: null, submitted_at: null, approved_by: null, approved_at: null,
    updated_at: "2026-12-12T09:00:00Z", steps: [], actions: ["edit", "submit", "cancel", "comment"],
  },
  crew: [], equipment: [], photos: [],
  progress: [{
    work_item_id: "w1", code: "1.1", name: "Örnek kalıp", unit: "m2", planned_quantity: "200.000", quantity: "60.000", percent: null,
    completion: "30.00", previous_percent: "20.00", backwards: false, reason: null,
  }],
};
const SUMMARY = {
  project_id: "p1", as_of: null, physical_percent: "18.00", reported_at: "2026-12-09",
  items: [
    { work_item_id: "w1", code: "1.1", name: "Örnek kalıp", unit: "m2", planned_quantity: "200.000", weight: "0.600000", quantity: "40.000",
      completion: "20.00", report_id: "r0", report_date: "2026-12-09" },
    { work_item_id: "w2", code: "1.2", name: "Örnek demir", unit: null, planned_quantity: null, weight: "0.400000", quantity: null,
      completion: "0.00", report_id: null, report_date: null },
  ],
};

type Call = { method: string; path: string; body?: unknown };

function serve() {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const url = new URL(request.url);
      const text = request.method === "GET" ? "" : await request.text();
      calls.push({ method: request.method, path: url.pathname, body: text ? JSON.parse(text) : undefined });
      if (url.pathname === "/api/v1/site/progress") return json(SUMMARY);
      if (url.pathname === "/api/v1/site/reports/r1") return json(DETAIL);
      return json([]);
    }),
  );
  return calls;
}

function wrap(children: ReactNode, path = "/") {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <I18nProvider>
        <ToastProvider>
          <ProjectProvider projects={[{ id: "p1", code: "P-01", name: "Örnek Proje", permissions: ["site.read", "site.daily_report.write"] }]}>
            <MemoryRouter initialEntries={[path]}>{children}</MemoryRouter>
          </ProjectProvider>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
}

const renderAt = (path: string) =>
  wrap(
    <Routes>
      <Route path="/site/*" element={<SiteRoutes />} />
    </Routes>,
    path,
  );

afterEach(() => vi.unstubAllGlobals());

describe("progress", () => {
  it("does exact decimal helpers", () => {
    expect([percentRatio("38.5"), percentRatio("100.00"), percentRatio("5"), percentRatio("0.00")]).toEqual(["0.385", "1.0000", "0.05", "0.0000"]);
    expect([decimalInput("12,50", 2), decimalInput("007", 2), decimalInput("1.2345", 3), decimalInput("-1", 2), decimalInput("", 2)]).toEqual([
      "12.5", "7", null, null, null,
    ]);
    expect([quantityPercent("1", "3"), quantityPercent("2", "3"), quantityPercent("250", "200"), quantityPercent("0.005", "1")]).toEqual([
      "33.33", "66.67", "100.00", "0.50",
    ]);
    expect([compareDecimal("9.5", "10"), compareDecimal("10.00", "10"), compareDecimal("100.01", "100")]).toEqual([-1, 0, 1]);
  });

  it("edits a progress line and asks for a reason when it goes backwards", async () => {
    const calls = serve();
    renderAt("/site/reports/r1/edit");
    const value = await screen.findByLabelText("Bugüne kadar yapılan");
    expect((value as HTMLInputElement).value).toBe("60");
    await screen.findByText("%30,00");
    fireEvent.change(value, { target: { value: "30" } });
    expect(await screen.findByText(/Önceki onaylı durumun altında/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Gerekçe"), { target: { value: "Örnek: ölçüm düzeltildi" } });
    fireEvent.click(screen.getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(calls.some((c) => c.method === "PATCH")).toBe(true));
    expect(calls.find((c) => c.method === "PATCH")!.body).toMatchObject({
      progress: [{ work_item_id: "w1", quantity: "30", reason: "Örnek: ölçüm düzeltildi" }],
    });
  });

  it("refuses a malformed quantity before sending", async () => {
    const calls = serve();
    renderAt("/site/reports/r1/edit");
    fireEvent.change(await screen.findByLabelText("Bugüne kadar yapılan"), { target: { value: "1,2345" } });
    fireEvent.click(screen.getByRole("button", { name: "Kaydet" }));
    expect(await screen.findByText("En fazla 3 ondalıklı, sıfır veya pozitif sayı girin")).toBeTruthy();
    expect(calls.some((c) => c.method === "PATCH")).toBe(false);
  });

  it("shows the progress lines in the day view", async () => {
    serve();
    renderAt("/site/reports/r1");
    const table = await screen.findByRole("table", { name: "İlerleme" });
    expect(within(table).getByText("60,000 m2")).toBeTruthy();
    expect(within(table).getByText("%30,00")).toBeTruthy();
    expect(within(table).getByText("%20,00")).toBeTruthy();
  });

  it("summarizes the project and the dashboard tile", async () => {
    serve();
    renderAt("/site/progress");
    const table = await screen.findByRole("table", { name: "İş kalemleri" });
    expect(within(table).getByText("Örnek demir")).toBeTruthy();
    expect(screen.getAllByText("%18,00").length).toBeGreaterThan(0);
  });

  it("renders the site.progress widget", async () => {
    serve();
    wrap(<SiteProgress projectId="p1" basis="approved" today="2026-12-12" />);
    expect(await screen.findByText("%18,00")).toBeTruthy();
    expect(screen.getByText(/1\/2 iş kalemine/)).toBeTruthy();
  });
});
