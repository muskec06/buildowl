import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ProjectProvider } from "@/app/project";
import { ToastProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import { wholeNumber } from "./reports";
import SiteRoutes from "./routes";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const document = (status: string) => ({
  id: "d1", doc_type: "site.daily_report", entity_id: "r1", project_id: "p1", number: status === "draft" ? null : "GNR-2026-0001",
  status, status_note: null, tags: [], amount: null, created_by: null, submitted_by: null, submitted_at: null, approved_by: null,
  approved_at: null, updated_at: "2026-12-12T09:00:00Z", steps: [], actions: status === "draft" ? ["edit", "submit", "cancel", "comment"] : ["comment"],
});
const REPORT = {
  id: "r1", project_id: "p1", report_date: "2026-12-10", weather: "rainy", temp_min: 4, temp_max: 11,
  work_done: "Örnek: B blok döşeme betonu", obstacles: null, note: null, headcount: 10, equipment_count: 1,
  document_id: "d1", number_series: null, status: "draft", changed_at: "2026-12-12T09:00:00Z",
};
const PHOTO = {
  id: "f1", project_id: "p1", attachment_id: "a1", filename: "P-01_20261210-081500_f1.jpg", has_thumbnail: true, width: 800, height: 600,
  latitude: null, longitude: null, taken_at: "2026-12-10T05:15:00Z", uploaded_by: "u1", uploader_name: "Örnek Şef", location_id: null,
  work_item_id: null, cost_code_id: null, tags: [], note: null, created_at: "2026-12-10T05:16:00Z", updated_at: "2026-12-10T05:16:00Z", can_edit: false,
};
const DETAIL = {
  report: REPORT, document: document("draft"),
  crew: [{ trade: "Kalıpçı", party_id: "f1", headcount: 6, note: null }, { trade: "Demirci", party_id: null, headcount: 4, note: null }],
  equipment: [{ name: "Beton pompası", quantity: 1, note: null }],
  progress: [],
  photos: [PHOTO],
};

type Call = { method: string; path: string; query: string; body?: unknown; key: string | null };

function serve({ create = 201, previous = DETAIL as unknown } = {}) {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const url = new URL(request.url);
      const text = request.method === "GET" ? "" : await request.text();
      calls.push({ method: request.method, path: url.pathname, query: url.search, body: text ? JSON.parse(text) : undefined, key: request.headers.get("Idempotency-Key") });
      if (url.pathname === "/api/v1/parties") return json([{ id: "f1", name: "Örnek Taşeron Kalıp" }]);
      if (url.pathname === "/api/v1/site/reports" && request.method === "GET") return json({ items: [REPORT], next_cursor: null });
      if (url.pathname === "/api/v1/site/reports" && request.method === "POST")
        return create === 201 ? json(DETAIL, 201) : json({ detail: { code: "report_exists" } }, create);
      if (url.pathname === "/api/v1/site/reports/previous") return json(previous);
      if (url.pathname === "/api/v1/site/reports/r1" && request.method === "GET") return json(DETAIL);
      return json([]);
    }),
  );
  return calls;
}

function renderAt(path: string, permissions = ["site.read", "site.daily_report.write"]) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <I18nProvider>
        <ToastProvider>
          <ProjectProvider projects={[{ id: "p1", code: "P-01", name: "Örnek Proje", permissions }]}>
            <MemoryRouter initialEntries={[path]}>
              <Routes>
                <Route path="/site/*" element={<SiteRoutes />} />
              </Routes>
            </MemoryRouter>
          </ProjectProvider>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("daily reports", () => {
  it("parses whole numbers", () => {
    expect([wholeNumber(" 6 "), wholeNumber("-3"), wholeNumber("1.5"), wholeNumber("")]).toEqual([6, -3, null, null]);
  });

  it("lists reports with weather and head count", async () => {
    serve();
    renderAt("/site/reports");
    const table = await screen.findByRole("table", { name: "Günlük raporlar" });
    expect(await within(table).findByText("Yağmurlu")).toBeTruthy();
    expect(within(table).getByText("10")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Yeni rapor" })).toBeTruthy();
  });

  it("copies crews from the previous day and creates the report", async () => {
    const calls = serve();
    renderAt("/site/reports/new");
    await screen.findByRole("heading", { name: "Yeni günlük rapor" });
    fireEvent.click(screen.getByRole("button", { name: "Önceki günden kopyala" }));
    await waitFor(() => expect(screen.getAllByLabelText("Meslek / ekip")).toHaveLength(2));
    expect(calls.find((c) => c.path === "/api/v1/site/reports/previous")!.query).toContain("project_id=p1");
    fireEvent.change(screen.getAllByLabelText("Kişi")[1]!, { target: { value: "5" } });
    fireEvent.change(screen.getByLabelText(/En düşük/), { target: { value: "3" } });
    fireEvent.change(screen.getByLabelText(/Yapılan işler/), { target: { value: "Örnek: kalıp söküm" } });
    fireEvent.click(screen.getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(true));
    const post = calls.find((c) => c.method === "POST")!;
    expect(post.body).toMatchObject({
      project_id: "p1", temp_min: 3, temp_max: null, work_done: "Örnek: kalıp söküm",
      crew: [{ trade: "Kalıpçı", party_id: "f1", headcount: 6 }, { trade: "Demirci", party_id: null, headcount: 5 }],
      equipment: [{ name: "Beton pompası", quantity: 1 }],
    });
    expect(post.key).toBeTruthy();
    expect(await screen.findByRole("table", { name: "Ekipler" })).toBeTruthy(); // the new report
  });

  it("checks lines and temperatures before sending", async () => {
    const calls = serve();
    renderAt("/site/reports/new");
    await screen.findByRole("heading", { name: "Yeni günlük rapor" });
    fireEvent.click(screen.getByRole("button", { name: "Ekip ekle" }));
    fireEvent.change(screen.getByLabelText(/En düşük/), { target: { value: "12" } });
    fireEvent.change(screen.getByLabelText(/En yüksek/), { target: { value: "5" } });
    fireEvent.click(screen.getByRole("button", { name: "Kaydet" }));
    expect(await screen.findByText("En düşük sıcaklık en yüksekten büyük olamaz")).toBeTruthy();
    expect(screen.getByText("Bu alan zorunlu")).toBeTruthy();
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });

  it("shows a refusal from the server on the date", async () => {
    serve({ create: 409 });
    renderAt("/site/reports/new");
    await screen.findByRole("heading", { name: "Yeni günlük rapor" });
    fireEvent.click(screen.getByRole("button", { name: "Kaydet" }));
    expect(await screen.findByText("Bu gün için rapor zaten var")).toBeTruthy();
  });

  it("shows the day with crews, machines and photos", async () => {
    serve();
    renderAt("/site/reports/r1");
    const crew = await screen.findByRole("table", { name: "Ekipler" });
    await waitFor(() => expect(within(crew).getByText("Örnek Taşeron Kalıp")).toBeTruthy());
    expect(within(screen.getByRole("table", { name: "Makineler" })).getByText("Beton pompası")).toBeTruthy();
    expect(screen.getByText("4 °C / 11 °C")).toBeTruthy();
    const photos = screen.getByRole("list", { name: "Günün fotoğrafları" });
    expect(within(photos).getByRole("img").getAttribute("src")).toBe("/api/v1/files/a1/thumbnail");
  });
});
