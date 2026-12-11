import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ProjectProvider } from "@/app/project";
import { ToastProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import SupplierRoutes from "./routes";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const ROW = {
  party_id: "f1", name: "Örnek Tedarikçi", roles: ["supplier"], tax_no: "1234567890", phone: null,
  categories: ["Beton"], expired_documents: 1, expiring_documents: 0, changed_at: "2026-12-11T09:00:00Z",
};
const DETAIL = {
  party_id: "f1", name: "Örnek Tedarikçi", roles: ["supplier"], tax_no: "1234567890", phone: null, email: null,
  address: null, note: null,
  profile: { tax_office: "Örnek VD", iban: null, payment_terms: null, categories: ["Beton"] },
  contacts: [{ id: "k1", name: "Örnek Kişi", title: "Satış", phone: null, email: null, note: null }],
  documents: [{ id: "b1", kind: "insurance", reference: "P-1", issued_on: null, valid_until: "2026-12-01", note: null, validity: "expired" }],
};

const EVALUATIONS = {
  criteria: ["quality", "time", "price", "communication", "safety"], count: 1, average: "3.80",
  by_criterion: { quality: "5.00", time: "2.00", price: "4.00", communication: "4.00", safety: "4.00" },
  delivery: { orders: 3, late: 1, on_time: 2, average_delay: "4.00" },
  items: [{ id: "e1", project_id: "p1", document_id: null, evaluated_on: "2026-12-11",
    scores: { quality: 5, time: 2, price: 4, communication: 4, safety: 4 }, average: "3.80", note: "Örnek not",
    evaluator_id: null, evaluator_name: "Örnek Değerlendiren", created_at: "2026-12-11T09:00:00Z" }],
};

function serve(errors: Record<string, unknown> = {}) {
  const calls: { method: string; path: string; search: string; body: unknown; key: string | null }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const url = new URL(request.url);
      const text = request.method === "GET" || request.method === "DELETE" ? "" : await request.text();
      const body = text && !text.startsWith("--") ? JSON.parse(text) : text;
      calls.push({ method: request.method, path: url.pathname, search: url.search, body, key: request.headers.get("Idempotency-Key") });
      const err = errors[`${request.method} ${url.pathname}`];
      if (err) return json({ detail: { code: err } }, 409);
      if (url.pathname === "/api/v1/supplier/suppliers") return json([ROW]);
      if (url.pathname === "/api/v1/supplier/categories") return json(["Beton"]);
      if (url.pathname === "/api/v1/supplier/suppliers/f1/evaluations") return json(EVALUATIONS);
      if (url.pathname === "/api/v1/supplier/suppliers/f1") return json(DETAIL);
      if (url.pathname === "/api/v1/parties" && request.method === "POST") return json({ ...DETAIL, id: "f9" }, 201);
      if (url.pathname.endsWith("/profile")) return json(DETAIL.profile);
      if (url.pathname.endsWith("/contacts") && request.method === "POST") return json({ ...DETAIL.contacts[0], id: "k2" }, 201);
      if (url.pathname === "/api/v1/files" && request.method === "GET")
        return json([{ id: "a1", filename: "police.pdf", size: 2048, document_id: null, project_id: null, entity: "supplier.document", entity_id: "b1" }]);
      return json([]);
    }),
  );
  return calls;
}

function renderAt(path: string, permissions = ["supplier.read", "supplier.write", "core.parties.write"]) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <I18nProvider>
        <ToastProvider>
          <ProjectProvider projects={[{ id: "p1", code: "P-01", name: "Örnek Proje", permissions }]}>
            <MemoryRouter initialEntries={[path]}>
              <Routes>
                <Route path="/supplier/*" element={<SupplierRoutes />} />
              </Routes>
            </MemoryRouter>
          </ProjectProvider>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("supplier list", () => {
  it("lists companies with document warnings and filters expired ones", async () => {
    const calls = serve();
    renderAt("/supplier");
    const table = await screen.findByRole("table", { name: "Firmalar" });
    await waitFor(() => expect(within(table).getByText("1 süresi geçmiş belge")).toBeTruthy());
    expect(within(table).getByText("Tedarikçi")).toBeTruthy();
    fireEvent.click(screen.getByLabelText("Süresi geçen belgesi olanlar"));
    await waitFor(() => expect(calls.some((c) => c.path === "/api/v1/supplier/suppliers" && c.search.includes("documents=expired"))).toBe(true));
  });

  it("hides the new button without card permission", async () => {
    serve();
    renderAt("/supplier", ["supplier.read"]);
    await screen.findByRole("table", { name: "Firmalar" });
    expect(screen.queryByRole("button", { name: "Yeni firma" })).toBeNull();
  });
});

describe("supplier form", () => {
  it("creates the card then the profile, each with its own key", async () => {
    const calls = serve();
    renderAt("/supplier/new");
    fireEvent.change(await screen.findByLabelText("Firma adı"), { target: { value: "Örnek Yapı" } });
    fireEvent.click(screen.getByLabelText("Taşeron"));
    fireEvent.change(screen.getByLabelText(/^Kategoriler/), { target: { value: "Beton, Demir ," } });
    fireEvent.click(screen.getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(calls.some((c) => c.path.endsWith("/profile"))).toBe(true));
    const card = calls.find((c) => c.path === "/api/v1/parties")!;
    const profile = calls.find((c) => c.path.endsWith("/profile"))!;
    expect(card.body).toMatchObject({ name: "Örnek Yapı", roles: ["subcontractor"], email: null });
    expect(profile).toMatchObject({ method: "PUT", path: "/api/v1/supplier/suppliers/f9/profile", body: { categories: ["Beton", "Demir"] } });
    expect(card.key).not.toBe(profile.key);
  });

  it("puts a duplicate name error on the name field", async () => {
    serve({ "POST /api/v1/parties": "duplicate_party_name" });
    renderAt("/supplier/new");
    fireEvent.change(await screen.findByLabelText("Firma adı"), { target: { value: "Örnek Tedarikçi" } });
    fireEvent.click(screen.getByRole("button", { name: "Kaydet" }));
    expect(await screen.findByText("Bu adla bir firma zaten var")).toBeTruthy();
  });
});

describe("supplier detail", () => {
  it("shows contacts, documents with validity and files; adds a contact", async () => {
    const calls = serve();
    renderAt("/supplier/f1");
    expect(await screen.findByRole("heading", { name: "Örnek Tedarikçi" })).toBeTruthy();
    expect(screen.getByRole("cell", { name: "Örnek Kişi" })).toBeTruthy();
    const doc = screen.getByRole("listitem", { name: "Sigorta poliçesi" });
    expect(within(doc).getByText("Süresi geçmiş")).toBeTruthy();
    await waitFor(() => expect(within(doc).getByRole("link", { name: "police.pdf" })).toBeTruthy());
    expect(calls.find((c) => c.path === "/api/v1/files")!.search).toBe("?entity=supplier.document&entity_id=b1");

    fireEvent.click(screen.getByRole("button", { name: "Kişi ekle" }));
    const form = screen.getByRole("form", { name: "Kişi ekle" });
    fireEvent.change(within(form).getByLabelText("Ad soyad"), { target: { value: "Yeni Kişi" } });
    fireEvent.click(within(form).getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(calls.some((c) => c.method === "POST" && c.path.endsWith("/contacts"))).toBe(true));
    expect(calls.find((c) => c.path.endsWith("/contacts"))!.body).toEqual({ name: "Yeni Kişi", title: null, phone: null, email: null, note: null });
  });

  it("explains why a document with files cannot be deleted", async () => {
    serve({ "DELETE /api/v1/supplier/documents/b1": "document_has_files" });
    renderAt("/supplier/f1");
    fireEvent.click(await screen.findByRole("button", { name: "Sil — Sigorta poliçesi" }));
    expect(await screen.findByText("Önce belgenin dosyalarını silin")).toBeTruthy();
  });
});

describe("supplier evaluation", () => {
  it("shows the score, criteria (unknown codes as is), delivery record and history", async () => {
    serve();
    renderAt("/supplier/f1", ["supplier.read", "supplier.evaluate"]);
    const table = await screen.findByRole("table", { name: "Performans değerlendirme" });
    expect(within(table).getByRole("cell", { name: "Örnek Değerlendiren" })).toBeTruthy();
    expect(within(table).getByRole("columnheader", { name: "safety" })).toBeTruthy();
    expect(screen.getAllByText("3,80 / 5").length).toBeGreaterThan(0);
    expect(screen.getByText(/vadesi olan 3 siparişin 1 tanesi gecikti/)).toBeTruthy();
    expect(screen.getByText("ortalama 4,0 gün gecikme")).toBeTruthy();
  });

  it("asks for every score before saving", async () => {
    const calls = serve();
    renderAt("/supplier/f1", ["supplier.read", "supplier.evaluate"]);
    fireEvent.click(await screen.findByRole("button", { name: "Değerlendir" }));
    const form = screen.getByRole("form", { name: "Değerlendir" });
    fireEvent.click(within(form).getByRole("button", { name: "Kaydet" }));
    expect(await screen.findByText("Tarih ve her ölçüt için puan gerekli")).toBeTruthy();
    expect(calls.some((c) => c.method === "POST" && c.path.endsWith("/evaluations"))).toBe(false);
  });
});
