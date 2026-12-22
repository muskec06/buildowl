import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ProjectProvider } from "@/app/project";
import { ToastProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import ProcurementRoutes from "./routes";
import { SupplierOrders } from "./sections";
import { OpenOrders } from "./widgets";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const document = (status: string, type = "procurement.request") => ({
  id: "d1", doc_type: type, entity_id: "r1", project_id: "p1", number: "TLP-2026-0001", status,
  status_note: null, tags: [], amount: null, created_by: null, submitted_by: null, submitted_at: null,
  approved_by: null, approved_at: null, updated_at: "2026-12-11T09:00:00Z", steps: [],
  actions: status === "draft" ? ["edit", "submit", "cancel", "comment"] : ["comment"],
});
const REQUEST = {
  id: "r1", project_id: "p1", request_date: "2026-12-11", needed_by: null, description: "Kaba inşaat",
  document_id: "d1", number_series: "TLP-2026-0001", status: "approved", line_count: 2, changed_at: "2026-12-11T09:00:00Z",
};
const LINES = [
  { id: "l1", position: 1, description: "Çimento", quantity: "10.000", unit: "ton", cost_code_id: "c1", work_item_id: null },
  { id: "l2", position: 2, description: "Kum", quantity: "2.500", unit: "m3", cost_code_id: "c1", work_item_id: null },
];
const quote = (id: string, party: string, net: string, cheapest: boolean, complete = true) => ({
  quote_id: id, party_id: party, quote_date: "2026-12-12", valid_until: null, net, gross: net, complete, cheapest, ordered: id === "q2",
});
const COMPARISON = {
  request_id: "r1",
  quotes: [quote("q1", "f1", "26000.25", true), quote("q2", "f2", "24000.00", false, false)],
  lines: [
    { request_line_id: "l1", position: 1, description: "Çimento", quantity: "10.000", unit: "ton",
      offers: [{ quote_id: "q1", unit_price: "2500.0000", net: "25000.00", cheapest: false },
               { quote_id: "q2", unit_price: "2400.0000", net: "24000.00", cheapest: true }] },
    { request_line_id: "l2", position: 2, description: "Kum", quantity: "2.500", unit: "m3",
      offers: [{ quote_id: "q1", unit_price: "400.1000", net: "1000.25", cheapest: true }, null] },
  ],
};

const ORDER = {
  id: "o1", project_id: "p1", party_id: "f1", request_id: "r1", quote_id: "q1", order_date: "2026-12-13",
  delivery_due: "2026-12-01", note: null, net: "26000.00", vat: "5100.00", gross: "31100.00", document_id: "d2",
  number_series: "SPR-2026-0001", status: "approved", fully_delivered: false, changed_at: "2026-12-13T09:00:00Z",
};
const ORDER_LINES = [
  { id: "ol1", position: 1, request_line_id: "l1", description: "Çimento", quantity: "10.000", unit: "ton",
    unit_price: "2500.0000", vat_rate: "0.200000", cost_code_id: "c1", work_item_id: null, net: "25000.00",
    gross: "30000.00", delivered: "4.000", open: "6.000", exceeds_request: false },
  { id: "ol2", position: 2, request_line_id: "l2", description: "Kum", quantity: "2.500", unit: "m3",
    unit_price: "400.0000", vat_rate: "0.100000", cost_code_id: "c1", work_item_id: null, net: "1000.00",
    gross: "1100.00", delivered: "0.000", open: "2.500", exceeds_request: true },
];
const DELIVERIES = [
  { id: "v1", order_id: "o1", project_id: "p1", delivered_on: "2026-12-14", waybill_no: "IRS-1", note: null,
    lines: [{ order_line_id: "ol1", quantity: "4.000" }], created_at: "2026-12-14T09:00:00Z" },
];

function serve(status = "approved") {
  const calls: { method: string; path: string; body: unknown; key: string | null }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const url = new URL(request.url);
      const text = request.method === "GET" || request.method === "DELETE" ? "" : await request.text();
      calls.push({ method: request.method, path: url.pathname, body: text ? JSON.parse(text) : undefined, key: request.headers.get("Idempotency-Key") });
      if (url.pathname === "/api/v1/parties")
        return json([{ id: "f1", name: "Örnek Tedarikçi A" }, { id: "f2", name: "Örnek Tedarikçi B" }]);
      if (url.pathname === "/api/v1/cost-codes") return json([{ id: "c1", parent_id: null, code: "01", name: "İnşaat" }]);
      if (url.pathname === "/api/v1/procurement/requests" && request.method === "GET")
        return json({ items: [REQUEST], next_cursor: null });
      if (url.pathname === "/api/v1/procurement/requests/r1")
        return json({ request: { ...REQUEST, status }, document: document(status), lines: LINES });
      if (url.pathname === "/api/v1/procurement/requests/r1/comparison") return json(COMPARISON);
      if (url.pathname === "/api/v1/procurement/orders" && request.method === "POST")
        return json({ order: { id: "o9" }, document: document("draft", "procurement.order"), lines: [] }, 201);
      if (url.pathname === "/api/v1/procurement/quotes/q1")
        return json({
          quote: { ...quote("q1", "f1", "26000.25", true), id: "q1", request_id: "r1", project_id: "p1", reference: "T-1", note: "nakliye dahil", vat: "0.00", changed_at: "2026-12-12T09:00:00Z" },
          lines: [
            { request_line_id: "l1", unit_price: "2500.0000", vat_rate: "0.2000" },
            { request_line_id: "l2", unit_price: "400.1000", vat_rate: "0.1000" },
          ],
        });
      if (url.pathname === "/api/v1/procurement/quotes" && request.method === "POST") return json({}, 201);
      if (url.pathname === "/api/v1/procurement/orders" && request.method === "GET")
        return json({ items: [ORDER], next_cursor: null });
      if (url.pathname === "/api/v1/procurement/orders/o1")
        return json({ order: ORDER, document: { ...document("approved", "procurement.order"), id: "d2", entity_id: "o1", number: "SPR-2026-0001" }, lines: ORDER_LINES });
      if (url.pathname === "/api/v1/procurement/orders/o1/deliveries") return json(DELIVERIES);
      if (url.pathname === "/api/v1/procurement/deliveries") return json(DELIVERIES[0], 201);
      if (url.pathname === "/api/v1/procurement/open-orders")
        return json({ count: 1, overdue: 1, gross: "31100.00", items: [{ order: ORDER, overdue: true }] });
      return json([]);
    }),
  );
  return calls;
}

const WRITER = ["procurement.read", "procurement.request.write", "procurement.quote.write", "procurement.order.write", "procurement.delivery.write", "core.amounts.read"];

function renderAt(path: string, permissions = WRITER, element?: React.ReactNode) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <I18nProvider>
        <ToastProvider>
          <ProjectProvider projects={[{ id: "p1", code: "P-01", name: "Örnek Proje", permissions }]}>
            <MemoryRouter initialEntries={[path]}>
              <Routes>
                <Route path="/procurement/*" element={<ProcurementRoutes />} />
                {element && <Route path="/x" element={element} />}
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

describe("request list", () => {
  it("lists requests and offers a new one to writers only", async () => {
    serve();
    renderAt("/procurement");
    const table = await screen.findByRole("table", { name: "Satın alma talepleri" });
    await waitFor(() => expect(within(table).getByText("Kaba inşaat")).toBeTruthy());
    expect(screen.getByRole("button", { name: "Yeni talep" })).toBeTruthy();
  });

  it("hides the new button for readers", async () => {
    serve();
    renderAt("/procurement", ["procurement.read"]);
    await screen.findByRole("table", { name: "Satın alma talepleri" });
    expect(screen.queryByRole("button", { name: "Yeni talep" })).toBeNull();
  });
});

describe("request form", () => {
  it("refuses incomplete lines", async () => {
    const calls = serve();
    renderAt("/procurement/requests/new");
    fireEvent.change(await screen.findByLabelText("Malzeme / hizmet 1"), { target: { value: "Çimento" } });
    fireEvent.click(screen.getByRole("button", { name: "Kaydet" }));
    expect(await screen.findByText("Her kalemde malzeme, miktar, birim ve gider türü gerekli")).toBeTruthy();
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });

  it("saves edited lines of a draft with a PATCH", async () => {
    const calls = serve("draft");
    renderAt("/procurement/requests/r1/edit");
    fireEvent.change(await screen.findByLabelText("Miktar 2"), { target: { value: "3,5" } });
    fireEvent.click(screen.getByRole("button", { name: "Sil 1" }));
    fireEvent.click(screen.getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(calls.some((c) => c.method === "PATCH")).toBe(true));
    const patch = calls.find((c) => c.method === "PATCH")!;
    expect(patch.path).toBe("/api/v1/procurement/requests/r1");
    expect(patch.body).toMatchObject({ lines: [{ description: "Kum", quantity: "3.500", unit: "m3", cost_code_id: "c1" }] });
  });
});

describe("request detail", () => {
  it("waits for approval before quotes", async () => {
    serve("draft");
    renderAt("/procurement/requests/r1");
    expect(await screen.findByText("Teklifler talep onaylandıktan sonra girilir")).toBeTruthy();
  });

  it("compares quotes and turns one into an order", async () => {
    const calls = serve();
    renderAt("/procurement/requests/r1");
    const card = await screen.findByText("Teklifler");
    await waitFor(() => expect(screen.getByText("En uygun teklif")).toBeTruthy());
    expect(screen.getAllByText("En düşük")).toHaveLength(2);
    expect(screen.getByText("Eksik teklif")).toBeTruthy();
    expect(screen.getByText("Teklif yok")).toBeTruthy();
    expect(card).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Siparişe dönüştür — Örnek Tedarikçi A" }));
    await waitFor(() => expect(calls.some((c) => c.path === "/api/v1/procurement/orders")).toBe(true));
    expect(calls.find((c) => c.path === "/api/v1/procurement/orders")!.body).toMatchObject({ quote_id: "q1" });
  });

  it("changes a quote with its own prices and VAT rates, but not an ordered one", async () => {
    const calls = serve();
    renderAt("/procurement/requests/r1");
    fireEvent.click(await screen.findByRole("button", { name: "Teklifi düzenle — Örnek Tedarikçi A" }));
    const price = await screen.findByLabelText("Birim fiyat (KDV hariç) — Çimento");
    expect(screen.getByLabelText("KDV — Kum").textContent).toContain("%10");
    expect(screen.queryByRole("button", { name: "Teklifi düzenle — Örnek Tedarikçi B" })).toBeNull();
    fireEvent.change(price, { target: { value: "2.450,5" } });
    fireEvent.blur(price);
    fireEvent.click(screen.getByRole("button", { name: "Teklifi kaydet" }));
    await waitFor(() => expect(calls.some((c) => c.method === "PATCH")).toBe(true));
    const body = calls.find((c) => c.method === "PATCH")!.body as { note: string; lines: { unit_price: string; vat_rate: string }[] };
    expect(body.note).toBe("nakliye dahil");
    expect(body.lines.map((l) => [Number(l.unit_price), l.vat_rate])).toEqual([[2450.5, "0.20"], [400.1, "0.10"]]);
  });

  it("asks for a price before saving a quote", async () => {
    const calls = serve();
    renderAt("/procurement/requests/r1");
    fireEvent.click(await screen.findByRole("button", { name: "Teklif ekle" }));
    fireEvent.click(screen.getByRole("button", { name: "Teklifi kaydet" }));
    expect(await screen.findByText("Bu alan zorunlu")).toBeTruthy();
    expect(calls.some((c) => c.path === "/api/v1/procurement/quotes")).toBe(false);
  });
});

describe("orders", () => {
  it("lists orders with their delivery state", async () => {
    serve();
    renderAt("/procurement/orders");
    const table = await screen.findByRole("table", { name: "Satın alma siparişleri" });
    await waitFor(() => expect(within(table).getByText("SPR-2026-0001")).toBeTruthy());
    expect(within(table).getByText("Teslim bekliyor")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Yeni sipariş" })).toBeTruthy();
  });

  it("shows open quantities, the request warning and records a delivery", async () => {
    const calls = serve();
    renderAt("/procurement/orders/o1");
    expect(await screen.findByText("Talepten fazla")).toBeTruthy();
    const deliveries = await screen.findByRole("table", { name: "Teslimler" });
    expect(within(deliveries).getByText("IRS-1")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Teslim gir" }));
    fireEvent.change(screen.getByLabelText("Teslim miktarı — Kum"), { target: { value: "3" } });
    fireEvent.click(screen.getByRole("button", { name: "Teslimi kaydet" }));
    expect(await screen.findByText("Teslim miktarı sipariş miktarını aşıyor")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Teslim miktarı — Kum"), { target: { value: "1,5" } });
    fireEvent.change(screen.getByLabelText(/^İrsaliye no/), { target: { value: "IRS-2" } });
    fireEvent.click(screen.getByRole("button", { name: "Teslimi kaydet" }));
    await waitFor(() => expect(calls.some((c) => c.path === "/api/v1/procurement/deliveries")).toBe(true));
    expect(calls.find((c) => c.path === "/api/v1/procurement/deliveries")!.body).toMatchObject({
      order_id: "o1", waybill_no: "IRS-2", lines: [{ order_line_id: "ol2", quantity: "1.500" }],
    });
  });

  it("does not offer deliveries without the permission", async () => {
    serve();
    renderAt("/procurement/orders/o1", ["procurement.read"]);
    await screen.findByRole("table", { name: "Teslimler" });
    expect(screen.queryByRole("button", { name: "Teslim gir" })).toBeNull();
  });
});

describe("open orders tile and company section", () => {
  it("counts open and overdue orders", async () => {
    serve();
    renderAt("/x", WRITER, <OpenOrders projectId="p1" basis="approved" today="2026-12-11" />);
    expect(await screen.findByText("Gecikmiş")).toBeTruthy();
    expect(screen.getByRole("link", { name: "SPR-2026-0001" })).toBeTruthy();
  });

  it("lists the company's orders", async () => {
    const calls = serve();
    renderAt("/x", WRITER, <SupplierOrders entityId="f1" projectId="p1" />);
    expect(await screen.findByText("SPR-2026-0001")).toBeTruthy();
    expect(calls.find((c) => c.path === "/api/v1/procurement/orders")).toBeTruthy();
  });
});
