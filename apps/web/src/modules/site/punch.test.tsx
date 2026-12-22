import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ProjectProvider } from "@/app/project";
import { ToastProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import SiteRoutes from "./routes";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const PHOTO = {
  id: "f1", project_id: "p1", attachment_id: "a1", filename: "P-01_20261210-081500_f1.jpg", has_thumbnail: true, width: 800, height: 600,
  latitude: null, longitude: null, taken_at: "2026-12-10T05:15:00Z", uploaded_by: "u1", uploader_name: "Örnek Şef", location_id: "l1",
  work_item_id: null, cost_code_id: null, tags: [], note: null, created_at: "2026-12-10T05:16:00Z", updated_at: "2026-12-10T05:16:00Z", can_edit: true,
};
const ITEM = {
  id: "k1", project_id: "p1", code: "EI-0001", title: "Örnek: duvar boyası kabarmış", description: null, location_id: "l1", work_item_id: null,
  party_id: "f1", party_name: "Örnek Taşeron Boya", due_date: "2026-12-01", status: "resolved", overdue: true, photo_count: 1,
  created_by: "u1", creator_name: "Örnek Şef", created_at: "2026-12-10T06:00:00Z", updated_at: "2026-12-10T06:00:00Z",
  status_changed_at: "2026-12-11T06:00:00Z", can_edit: true, transitions: ["closed", "open"],
};
const DETAIL = {
  item: ITEM,
  photos: [{ stage: "open", photo: PHOTO }],
  events: [
    { from_status: null, to_status: "open", note: null, actor_name: "Örnek Şef", at: "2026-12-10T06:00:00Z" },
    { from_status: "open", to_status: "resolved", note: "Boya yenilendi", actor_name: "Örnek Şef", at: "2026-12-11T06:00:00Z" },
  ],
};

type Call = { method: string; path: string; query: string; body?: unknown };

const CLOSED = { ...DETAIL, item: { ...ITEM, status: "closed", overdue: false, can_edit: false, transitions: ["open"] } };

function serve() {
  const calls: Call[] = [];
  let closed = false;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const url = new URL(request.url);
      const text = request.method === "GET" ? "" : await request.text();
      calls.push({ method: request.method, path: url.pathname, query: url.search, body: text ? JSON.parse(text) : undefined });
      if (url.pathname === "/api/v1/parties") return json([{ id: "f1", name: "Örnek Taşeron Boya" }]);
      if (url.pathname === "/api/v1/projects/p1/locations") return json([{ id: "l1", parent_id: null, code: "B3", name: "B blok 3. kat" }]);
      if (url.pathname === "/api/v1/site/photos/f1") return json(PHOTO);
      if (url.pathname === "/api/v1/site/punch" && request.method === "GET") return json({ items: [ITEM], next_cursor: null });
      if (url.pathname === "/api/v1/site/punch" && request.method === "POST") return json(DETAIL, 201);
      if (url.pathname === "/api/v1/site/punch/k1/transition") {
        closed = true;
        return json(CLOSED);
      }
      if (url.pathname === "/api/v1/site/punch/k1") return json(closed ? CLOSED : DETAIL);
      return json([]);
    }),
  );
  return calls;
}

function renderAt(path: string, permissions = ["site.read", "site.punch.write", "site.punch.close"]) {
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

describe("punch list", () => {
  it("lists items with firm, status and overdue mark", async () => {
    const calls = serve();
    renderAt("/site/punch");
    const table = await screen.findByRole("table", { name: "Eksik işler" });
    expect(await within(table).findByText("EI-0001")).toBeTruthy();
    expect(within(table).getByText("Örnek Taşeron Boya")).toBeTruthy();
    expect(within(table).getByText("Gecikmiş")).toBeTruthy();
    expect(within(table).getByText("Giderildi")).toBeTruthy();
    fireEvent.click(screen.getByLabelText("Yalnız gecikmiş"));
    await waitFor(() => expect(calls.some((c) => c.query.includes("overdue=true"))).toBe(true));
  });

  it("opens an item from a photo with the photo's place", async () => {
    const calls = serve();
    renderAt("/site/punch/new?photo=f1");
    await screen.findByRole("heading", { name: "Yeni eksik iş" });
    expect(await screen.findByRole("list", { name: "Fotoğraflar" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Kaydet" }));
    expect(await screen.findByText("Bu alan zorunlu")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Başlık"), { target: { value: "Örnek: duvar boyası kabarmış" } });
    fireEvent.click(screen.getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(true));
    expect(calls.find((c) => c.method === "POST")!.body).toMatchObject({
      project_id: "p1", title: "Örnek: duvar boyası kabarmış", location_id: "l1", photo_ids: ["f1"],
    });
    expect(await screen.findByRole("list", { name: "Geçmiş" })).toBeTruthy(); // the new item
  });

  it("shows history and closes the item", async () => {
    const calls = serve();
    renderAt("/site/punch/k1");
    const history = await screen.findByRole("list", { name: "Geçmiş" });
    expect(within(history).getByText("Boya yenilendi")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Geri gönder" })).toBeTruthy();
    fireEvent.change(screen.getAllByRole("textbox")[0]!, { target: { value: "Kontrol edildi" } });
    fireEvent.click(screen.getByRole("button", { name: "Kapat" }));
    await waitFor(() => expect(calls.some((c) => c.path.endsWith("/transition"))).toBe(true));
    expect(calls.find((c) => c.path.endsWith("/transition"))!.body).toEqual({ to: "closed", note: "Kontrol edildi", photo_ids: [] });
    expect(await screen.findByRole("button", { name: "Yeniden aç" })).toBeTruthy();
  });

  it("offers punch entry from the photo view", async () => {
    serve();
    vi.stubGlobal("fetch", vi.fn(async (request: Request) => {
      const url = new URL(request.url);
      if (url.pathname === "/api/v1/site/photos") return json({ items: [PHOTO], next_cursor: null });
      if (url.pathname === "/api/v1/site/punch") return json({ items: [ITEM], next_cursor: null });
      return json([]);
    }));
    renderAt("/site/photos");
    const grid = await screen.findByRole("list", { name: "Şantiye fotoğrafları" });
    fireEvent.click(within(grid).getByRole("button"));
    const dialog = await screen.findByRole("dialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "Eksik iş aç" }));
    expect(await screen.findByRole("heading", { name: "Yeni eksik iş" })).toBeTruthy();
  });
});
