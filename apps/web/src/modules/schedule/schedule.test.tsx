import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ProjectProvider } from "@/app/project";
import { DesignProvider, ToastProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import { parseHolidays } from "./CalendarDialog";
import ScheduleRoutes from "./routes";
import { linkText } from "./schedule";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const activity = (id: string, code: string, start: string, finish: string, extra: object = {}) => ({
  id, code, name: `Örnek ${code}`, work_item_id: null, duration: 2, weight: null, not_before: null, sort_order: 0,
  planned_start: start, planned_finish: finish, total_float: 0, critical: true, baseline_start: null, baseline_finish: null,
  actual_start: null, actual_finish: null, ...extra,
});
const PLAN = {
  project_id: "p1", exists: true, start_date: "2027-01-04", finish_date: "2027-01-08", work_saturday: false, holidays: ["2027-01-06"],
  baseline_saved_at: null, can_write: true,
  activities: [
    activity("a", "A10", "2027-01-04", "2027-01-05"),
    activity("b", "A20", "2027-01-07", "2027-01-08"),
    activity("c", "A30", "2027-01-04", "2027-01-04", { duration: 1, total_float: 3, critical: false }),
  ],
  dependencies: [{ id: "d1", predecessor_id: "a", successor_id: "b", kind: "FS", lag: 0 }],
};

const CURVE = {
  project_id: "p1", basis: "week", as_of: "2027-01-06", threshold: "5", behind: true,
  planned_now: "42.86", baseline_now: "40.00", actual_now: "30.00", variance: "-12.86",
  points: [
    { date: "2027-01-03", planned: "0.00", baseline: "0.00", actual: "0.00" },
    { date: "2027-01-10", planned: "71.43", baseline: "60.00", actual: null },
    { date: "2027-01-12", planned: "100.00", baseline: "100.00", actual: null },
  ],
};

type Call = { method: string; path: string; query: string; body?: unknown };

function serve(plan: object = PLAN) {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const url = new URL(request.url);
      const json_ = (request.headers.get("content-type") ?? "").includes("json");
      const text = request.method === "GET" || !json_ ? "" : await request.text();
      calls.push({ method: request.method, path: url.pathname, query: url.search, body: text ? JSON.parse(text) : undefined });
      if (url.pathname === "/api/v1/schedule/plan") return json(plan);
      if (url.pathname === "/api/v1/schedule/plan/baseline") return json(plan);
      if (url.pathname === "/api/v1/schedule/curve") return json(CURVE);
      if (url.pathname === "/api/v1/schedule/import") return json({ ...IMPORT, dry_run: url.searchParams.get("dry_run") !== "false" });
      if (url.pathname.startsWith("/api/v1/schedule/activities")) return json(PLAN.activities[0], request.method === "POST" ? 201 : 200);
      if (url.pathname === "/api/v1/schedule/dependencies") return json(PLAN.dependencies[0], 201);
      return json([]);
    }),
  );
  return calls;
}

const IMPORT = {
  dry_run: true, start_date: "2027-01-04", cycle: false, counts: { create: 3, error: 1 },
  rows: [
    { kind: "work_item", code: "1.1", name: "Örnek kazı", action: "create", error: null },
    { kind: "activity", code: "1.1", name: "Örnek kazı", action: "create", error: null },
    { kind: "dependency", code: "1.1 → 1.2", name: "FS +0", action: "create", error: null },
    { kind: "dependency", code: "1.3", name: "", action: "error", error: "schedule_import_sf_link" },
  ],
};

function renderPlan(permissions = ["schedule.read", "schedule.write"], path = "/schedule") {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <I18nProvider>
        <DesignProvider theme="light">
        <ToastProvider>
          <ProjectProvider projects={[{ id: "p1", code: "P-01", name: "Örnek Proje", permissions }]}>
            <MemoryRouter initialEntries={[path]}>
              <Routes>
                <Route path="/schedule/*" element={<ScheduleRoutes />} />
              </Routes>
            </MemoryRouter>
          </ProjectProvider>
        </ToastProvider>
        </DesignProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("schedule helpers", () => {
  it("parses holidays and writes link text", () => {
    expect(parseHolidays("01.01.2027\n23.04.2027, 01.01.2027")).toEqual(["2027-01-01", "2027-04-23"]);
    expect(parseHolidays("")).toEqual([]);
    expect(parseHolidays("32.01.2027")).toBeNull();
    expect(linkText("FS", 0)).toBe("FS");
    expect(linkText("SS", -2)).toBe("SS −2");
    expect(linkText("FF", 3)).toBe("FF +3");
  });
});

describe("plan screen", () => {
  it("shows the Gantt with the critical path and the activity table", async () => {
    serve();
    renderPlan();
    const table = await screen.findByRole("table", { name: "Aktiviteler" });
    expect(screen.getByTestId("gantt-bar-A10").dataset.critical).toBe("true");
    expect(screen.getByTestId("gantt-bar-A30").dataset.critical).toBeUndefined();
    const rows = within(table).getAllByRole("row");
    expect(rows[1]!.textContent).toContain("A10");
    expect(within(table).getAllByText("Kritik")).toHaveLength(2);
    expect(rows.find((r) => r.textContent?.includes("A20"))!.textContent).toContain("A10"); // predecessor
  });

  it("asks before moving a bar and saves the date as a constraint", async () => {
    const calls = serve();
    renderPlan();
    const row = await screen.findByRole("button", { name: /^A20 Örnek A20/ });
    fireEvent.keyDown(row, { key: "ArrowRight" });
    const dialog = await screen.findByRole("dialog", { name: "Başlangıcı değiştir" });
    expect(dialog.textContent).toContain("A20 en erken 08.01.2027");
    fireEvent.click(within(dialog).getByRole("button", { name: "Onayla" }));
    await waitFor(() => expect(calls.some((c) => c.method === "PATCH")).toBe(true));
    const patch = calls.find((c) => c.method === "PATCH")!;
    expect(patch.path).toBe("/api/v1/schedule/activities/b");
    expect(patch.body).toEqual({ not_before: "2027-01-08" });
  });

  it("adds an activity and saves the baseline", async () => {
    const calls = serve();
    renderPlan();
    fireEvent.click(await screen.findByRole("button", { name: "Aktivite ekle" }));
    const dialog = await screen.findByRole("dialog", { name: "Aktivite ekle" });
    fireEvent.change(within(dialog).getByLabelText("Kod"), { target: { value: "A40" } });
    fireEvent.change(within(dialog).getByLabelText("Aktivite"), { target: { value: "Örnek çatı" } });
    fireEvent.change(within(dialog).getByLabelText(/^Süre/), { target: { value: "0" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(true));
    expect(calls.find((c) => c.method === "POST")!.body).toMatchObject({ project_id: "p1", code: "A40", name: "Örnek çatı", duration: 0, not_before: null });

    fireEvent.click(screen.getByRole("button", { name: "Temel planı kaydet" }));
    const confirm = await screen.findByRole("dialog", { name: "Temel planı kaydet" });
    fireEvent.click(within(confirm).getByRole("button", { name: "Onayla" }));
    await waitFor(() => expect(calls.some((c) => c.path === "/api/v1/schedule/plan/baseline")).toBe(true));
  });

  it("shows the curve with today's variance and the delay warning", async () => {
    const calls = serve();
    renderPlan();
    expect(await screen.findByText("Plan gerisinde")).toBeTruthy();
    expect(screen.getByText("%42,86")).toBeTruthy();
    expect(screen.getByText("%30,00")).toBeTruthy();
    expect(screen.getByText("−12,86 puan")).toBeTruthy();
    fireEvent.mouseDown(screen.getByRole("tab", { name: "Tablo" }));
    await screen.findAllByText("%71,43");
    expect(screen.getAllByText("%71,43").length).toBeGreaterThan(0);
    expect(screen.getAllByText("%60,00").length).toBeGreaterThan(0);
    fireEvent.click(screen.getAllByRole("button", { name: "Ay" }).at(-1)!); // the curve card follows the Gantt
    await waitFor(() => expect(calls.some((c) => c.path === "/api/v1/schedule/curve" && c.query.includes("basis=month"))).toBe(true));
  });

  it("previews an XML import, then applies it", async () => {
    const calls = serve();
    renderPlan(["schedule.read", "schedule.write", "core.structure.write"], "/schedule/import");
    const xml = new File(["<Project/>"], "ornek.xml", { type: "application/xml" });
    fireEvent.change(await screen.findByLabelText("XML dosyası seç"), { target: { files: [xml] } });
    const table = await screen.findByRole("table", { name: "Önizleme" });
    expect(within(table).getAllByRole("row")).toHaveLength(5);
    expect(screen.getByText("Eklenecek: 3")).toBeTruthy();
    expect(within(table).getByText(/SF\) bağı desteklenmiyor/)).toBeTruthy();
    const preview = calls.find((c) => c.path === "/api/v1/schedule/import")!;
    expect(preview.query).toContain("dry_run=true");
    fireEvent.click(screen.getByRole("button", { name: "Uygula" }));
    await waitFor(() => expect(calls.some((c) => c.path === "/api/v1/schedule/import" && c.query.includes("dry_run=false"))).toBe(true));
    expect(await screen.findByRole("table", { name: "Aktiviteler" })).toBeTruthy(); // back on the plan
  });

  it("refuses the import screen without structure rights", async () => {
    serve();
    renderPlan(["schedule.read", "schedule.write"], "/schedule/import");
    expect(await screen.findByText(/proje yapısı yazma yetkisi/)).toBeTruthy();
  });

  it("is read only without the write permission", async () => {
    serve({ ...PLAN, can_write: false });
    renderPlan(["schedule.read"]);
    await screen.findByRole("table", { name: "Aktiviteler" });
    expect(screen.queryByRole("button", { name: "Aktivite ekle" })).toBeNull();
    expect(screen.queryByRole("button", { name: /^Düzenle/ })).toBeNull();
  });

  it("explains an empty plan", async () => {
    serve({ ...PLAN, exists: false, activities: [], dependencies: [], start_date: null, finish_date: null });
    renderPlan();
    expect(await screen.findByText("Henüz aktivite yok")).toBeTruthy();
  });
});
