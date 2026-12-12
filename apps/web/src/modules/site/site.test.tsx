import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ProjectProvider } from "@/app/project";
import { ToastProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import { parseTags } from "./parts";
import SiteRoutes from "./routes";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const photo = (id: string, extra: Record<string, unknown> = {}) => ({
  id, project_id: "p1", attachment_id: `a-${id}`, filename: `P-01_20261210-143000_${id}.jpg`, has_thumbnail: true,
  width: 800, height: 600, latitude: null, longitude: null, taken_at: "2026-12-10T11:30:00Z", uploaded_by: "u1",
  uploader_name: "Örnek Şef", location_id: "l1", work_item_id: null, cost_code_id: null, tags: ["beton"],
  note: null, created_at: "2026-12-10T11:31:00Z", updated_at: "2026-12-10T11:31:00Z", can_edit: true, ...extra,
});

type Call = { method: string; path: string; query: string; headers: Headers; form?: FormData; body?: unknown };

function serve({ uploadStatus = 201 } = {}) {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const url = new URL(request.url);
      const call: Call = { method: request.method, path: url.pathname, query: url.search, headers: request.headers };
      if (request.method === "POST") call.form = await request.formData();
      else if (request.method === "PATCH") call.body = JSON.parse(await request.text());
      calls.push(call);
      if (url.pathname === "/api/v1/projects/p1/locations")
        return json([{ id: "l1", parent_id: null, code: "B1", name: "Örnek Blok", kind: null }]);
      if (url.pathname === "/api/v1/projects/p1/work-items") return json([]);
      if (url.pathname === "/api/v1/cost-codes") return json([]);
      if (url.pathname === "/api/v1/site/photos" && request.method === "GET")
        return json({ items: [photo("f1"), photo("f2", { can_edit: false, tags: [] })], next_cursor: null });
      if (url.pathname === "/api/v1/site/photos" && request.method === "POST") return json(photo("f3"), uploadStatus);
      if (url.pathname === "/api/v1/site/photos/f1" && request.method === "PATCH") return json(photo("f1"));
      if (url.pathname === "/api/v1/site/photos/f1" && request.method === "DELETE") return new Response(null, { status: 204 });
      return json([]);
    }),
  );
  return calls;
}

function renderAt(path: string, permissions = ["site.read", "site.photo.upload"]) {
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

describe("site photos", () => {
  it("parses comma separated tags", () => {
    expect(parseTags(" beton, Kalıp ,, ")).toEqual(["beton", "Kalıp"]);
  });

  it("shows the gallery with thumbnails and filters by tag", async () => {
    const calls = serve();
    renderAt("/site/photos");
    const grid = await screen.findByRole("list", { name: "Şantiye fotoğrafları" });
    const images = within(grid).getAllByRole("img");
    expect(images[0]!.getAttribute("src")).toBe("/api/v1/files/a-f1/thumbnail");
    await waitFor(() => expect(within(grid).getAllByText(/B1 Örnek Blok · beton/)).toHaveLength(1));
    fireEvent.change(screen.getByLabelText("Etiket"), { target: { value: "kalıp" } });
    await waitFor(() => expect(calls.some((c) => c.path === "/api/v1/site/photos" && c.query.includes("tag=kal"))).toBe(true));
    expect(screen.getByRole("button", { name: "Fotoğraf yükle" })).toBeTruthy();
  });

  it("edits and deletes a photo from the large view", async () => {
    const calls = serve();
    renderAt("/site/photos");
    const grid = await screen.findByRole("list", { name: "Şantiye fotoğrafları" });
    fireEvent.click(within(grid).getAllByRole("button")[0]!);
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getAllByRole("img").some((i) => i.getAttribute("src") === "/api/v1/files/a-f1/content")).toBe(true);
    fireEvent.change(within(dialog).getByLabelText("Etiketler"), { target: { value: "beton, döşeme" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(calls.find((c) => c.method === "PATCH")?.body).toMatchObject({ tags: ["beton", "döşeme"], location_id: "l1" }));
    expect(calls.find((c) => c.method === "PATCH")!.headers.get("Idempotency-Key")).toBeTruthy();

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    fireEvent.click(within(grid).getAllByRole("button")[0]!);
    const again = await screen.findByRole("dialog");
    fireEvent.click(within(again).getByRole("button", { name: "Sil" }));
    fireEvent.click(within(again).getByRole("button", { name: "Silmeyi onayla" }));
    await waitFor(() => expect(calls.some((c) => c.method === "DELETE" && c.path === "/api/v1/site/photos/f1")).toBe(true));
  });

  it("shows a read-only view of someone else's photo", async () => {
    serve();
    renderAt("/site/photos", ["site.read"]);
    const grid = await screen.findByRole("list", { name: "Şantiye fotoğrafları" });
    expect(screen.queryByRole("button", { name: "Fotoğraf yükle" })).toBeNull();
    fireEvent.click(within(grid).getAllByRole("button")[1]!);
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).queryByRole("button", { name: "Kaydet" })).toBeNull();
  });

  it("uploads each chosen photo with its own key and the chosen details", async () => {
    const calls = serve();
    renderAt("/site/photos/upload");
    fireEvent.change(screen.getByLabelText(/Etiketler/), { target: { value: "beton, kalıp" } });
    const files = [new File(["a"], "IMG_1.jpg", { type: "image/jpeg", lastModified: Date.UTC(2026, 11, 10, 8) }),
                   new File(["b"], "IMG_2.jpg", { type: "image/jpeg" })];
    fireEvent.change(screen.getByLabelText("Galeriden seç"), { target: { files } });
    await waitFor(() => expect(screen.getAllByText("Yüklendi")).toHaveLength(2));
    const posts = calls.filter((c) => c.method === "POST");
    expect(posts).toHaveLength(2);
    expect(posts[0]!.form!.get("project_id")).toBe("p1");
    expect(posts[0]!.form!.getAll("tags")).toEqual(["beton", "kalıp"]);
    expect(posts.map((p) => p.form!.get("taken_at"))).toContain("2026-12-10T08:00:00.000Z");
    const keys = posts.map((p) => p.headers.get("Idempotency-Key"));
    expect(new Set(keys).size).toBe(2);
  });

  it("marks a photo that was already uploaded", async () => {
    serve({ uploadStatus: 200 });
    renderAt("/site/photos/upload");
    fireEvent.change(screen.getByLabelText("Fotoğraf çek"), { target: { files: [new File(["a"], "x.jpg", { type: "image/jpeg" })] } });
    expect(await screen.findByText("Zaten yüklenmiş")).toBeTruthy();
  });

  it("refuses upload without permission", () => {
    serve();
    renderAt("/site/photos/upload", ["site.read"]);
    expect(screen.getByText("Fotoğraf yükleme yetkiniz yok")).toBeTruthy();
  });
});
