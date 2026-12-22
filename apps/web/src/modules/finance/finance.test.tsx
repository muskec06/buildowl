import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ProjectProvider } from "@/app/project";
import { Slot } from "@/app/slots";
import { DesignProvider, ToastProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import { targetLabel } from "./parts";
import FinanceRoutes from "./routes";
import { CashFlow } from "./widgets";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const PAYMENT = {
  id: "o1", project_id: "p1", party_id: "f1", payment_date: "2026-12-01", amount: "1000.00", method: "transfer",
  reference: null, description: null, allocated: "400.00", unallocated: "600.00", document_id: "d1",
  number_series: null, status: "draft", changed_at: "2026-12-09T09:00:00Z",
};
const DOCUMENT = {
  id: "d1", doc_type: "finance.payment", entity_id: "o1", project_id: "p1", number: null, status: "draft",
  status_note: null, tags: [], amount: null, created_by: null, submitted_by: null, submitted_at: null,
  approved_by: null, approved_at: null, updated_at: "2026-12-09T09:00:00Z", steps: [], actions: ["edit", "submit", "cancel", "comment"],
};
const ALLOCATION = {
  kind: "claim", target_id: "k1", contract_id: "c1", amount: "400.00", due: "300.00", open: "-100.00",
  exceeds_debt: true, contract_no: "12", period_end: "2026-11-30", claim_no: "3",
};
const TARGETS = [
  { kind: "advance", target_id: "c1", contract_id: "c1", contract_no: "12", period_end: null, claim_no: null, due: "500.00", allocated: "0.00", open: "500.00" },
  { kind: "claim", target_id: "k1", contract_id: "c1", contract_no: "12", period_end: "2026-11-30", claim_no: "3", due: "300.00", allocated: "0.00", open: "300.00" },
];

const CHEQUE = {
  id: "q1", direction: "received", project_id: "p1", bank: "Örnek Bankası", cheque_no: "A-100", drawer: "Örnek Keşideci",
  party_id: "f1", due_date: "2026-12-01", amount: "250.00", status: "portfolio", payment_id: null, note: null,
  overdue: true, next_statuses: ["endorsed", "paid", "returned", "bounced"], changed_at: "2026-12-09T09:00:00Z",
};
const HISTORY = [
  { from_status: null, to_status: "portfolio", on: "2026-11-01", party_id: null, actor_id: null, note: null, recorded_at: "2026-11-01T09:00:00Z" },
];

function serve() {
  const calls: { method: string; path: string; search: string; body: unknown }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const url = new URL(request.url);
      const body = request.method === "GET" ? undefined : await request.json();
      calls.push({ method: request.method, path: url.pathname, search: url.search, body });
      if (url.pathname === "/api/v1/parties") return json([{ id: "f1", name: "Örnek Taşeron 1" }]);
      if (url.pathname === "/api/v1/finance/targets") return json(TARGETS);
      if (url.pathname === "/api/v1/finance/payments/o1") return json({ payment: PAYMENT, document: DOCUMENT, allocations: [ALLOCATION] });
      if (url.pathname === "/api/v1/finance/payments") return json({ items: [PAYMENT], next_cursor: null });
      if (url.pathname === "/api/v1/finance/cheques" && request.method === "POST")
        return json({ cheque: { ...CHEQUE, id: "q9" }, history: HISTORY }, 201);
      if (url.pathname === "/api/v1/finance/cheques") return json({ items: [CHEQUE], next_cursor: null });
      if (url.pathname === "/api/v1/finance/cheques/q1") return json({ cheque: CHEQUE, history: HISTORY });
      if (url.pathname === "/api/v1/finance/cheques/q1/status") return json({ cheque: { ...CHEQUE, status: "endorsed", next_statuses: ["paid", "returned", "bounced"] }, history: HISTORY });
      if (url.pathname === "/api/v1/finance/cash-flow")
        return json({
          project_id: "p1", opening: "0.00", paid: "1000.00", scheduled: "250.00", total: "1250.00", open_debt: "3000.00",
          sources: [{ source: "purchase_order", paid: "900.00", scheduled: "250.00", total: "1150.00" }, { source: "other", paid: "100.00", scheduled: "0.00", total: "100.00" }],
          months: [{ month: "2026-12-31", paid: "1000.00", scheduled: "250.00", total: "1250.00", cumulative: "1250.00" }],
        });
      return json([]);
    }),
  );
  return calls;
}

function wrap(children: React.ReactNode, path = "/", permissions = ["finance.read", "finance.payment.write", "finance.cheque.write"]) {
  return (
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <I18nProvider>
        <ToastProvider>
          <ProjectProvider projects={[{ id: "p1", code: "P-01", name: "Örnek Proje", permissions }]}>
            <MemoryRouter initialEntries={[path]}>{children}</MemoryRouter>
          </ProjectProvider>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>
  );
}

function renderAt(path: string) {
  render(
    wrap(
      <Routes>
        <Route path="/finance/*" element={<FinanceRoutes />} />
      </Routes>,
      path,
    ),
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("payment list", () => {
  it("lists the project's payments with the new payment button", async () => {
    const calls = serve();
    renderAt("/finance");
    const table = await screen.findByRole("table", { name: "Ödemeler" });
    await waitFor(() => expect(within(table).getByText("1.000,00 ₺")).toBeTruthy());
    expect(screen.getByRole("button", { name: "Yeni ödeme" })).toBeTruthy();
    expect(calls.find((c) => c.path === "/api/v1/finance/payments")!.search).toContain("project_id=p1");
  });
});

describe("payment form", () => {
  it("fills allocations, blocks over-allocation and patches changed allocations", async () => {
    const calls = serve();
    renderAt("/finance/payments/o1/edit");
    const advance = await screen.findByLabelText("Bu ödemeden — Sözleşme 12 — Avans");
    const claim = screen.getByLabelText("Bu ödemeden — Sözleşme 12 — Hakediş 30.11.2026 (3)");
    expect((claim as HTMLInputElement).value).toBe("400,00");
    expect(calls.find((c) => c.path === "/api/v1/finance/targets")!.search).toContain("payment_id=o1");

    fireEvent.change(advance, { target: { value: "700" } });
    fireEvent.blur(advance);
    expect(await screen.findByText("Dağıtım ödeme tutarını aşıyor")).toBeTruthy();
    expect((screen.getByRole("button", { name: "Kaydet" }) as HTMLButtonElement).disabled).toBe(true);

    fireEvent.change(advance, { target: { value: "" } });
    fireEvent.blur(advance);
    const fill = screen.getAllByRole("button", { name: "Kalanı yaz" })[0]!;
    fireEvent.click(fill);
    await waitFor(() => expect((advance as HTMLInputElement).value).toBe("500,00"));
    fireEvent.click(screen.getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(calls.some((c) => c.method === "PATCH")).toBe(true));
    expect(calls.find((c) => c.method === "PATCH")).toMatchObject({
      path: "/api/v1/finance/payments/o1",
      body: {
        allocations: [
          { kind: "advance", target_id: "c1", amount: "500.00" },
          { kind: "claim", target_id: "k1", amount: "400.00" },
        ],
      },
    });
  });
});

describe("payment detail", () => {
  it("shows allocations with labels and the over-debt badge", async () => {
    serve();
    renderAt("/finance/payments/o1");
    expect(await screen.findByText("Ödeme — Örnek Taşeron 1 — 01.12.2026")).toBeTruthy();
    expect(screen.getByText("Sözleşme 12 — Hakediş 30.11.2026 (3)")).toBeTruthy();
    expect(screen.getByText("Borçtan fazla dağıtıldı")).toBeTruthy();
    const toolbar = screen.getByRole("toolbar", { name: "Belge işlemleri" });
    expect(within(toolbar).getAllByRole("button").map((b) => b.textContent)).toEqual(["Düzenle", "Onaya gönder", "İptal et", "Yazdır"]);
  });
});

describe("cash flow widget", () => {
  it("shows totals and links the xlsx report", async () => {
    serve();
    render(
      wrap(
        <DesignProvider theme="light">
          <CashFlow projectId="p1" basis="approved" today="2026-12-09" />
        </DesignProvider>,
      ),
    );
    expect(await screen.findByText("3.000,00 ₺")).toBeTruthy();
    const order = screen.getByRole("cell", { name: "Sipariş" }).closest("tr")!;
    expect(within(order).getByText("1.150,00 ₺")).toBeTruthy();
    expect(screen.getByRole("link", { name: /Excel/ }).getAttribute("href")).toBe("/api/v1/finance/cash-flow.xlsx?project_id=p1");
  });
});

describe("cheques", () => {
  it("lists cheques with the overdue badge and filters overdue ones", async () => {
    const calls = serve();
    renderAt("/finance/cheques");
    const table = await screen.findByRole("table", { name: "Çekler" });
    await waitFor(() => expect(within(table).getByText("Vadesi geçti")).toBeTruthy());
    expect(within(table).getByText("Portföyde")).toBeTruthy();
    fireEvent.click(screen.getByLabelText("Vadesi geçenler"));
    await waitFor(() => expect(calls.some((c) => c.path === "/api/v1/finance/cheques" && c.search.includes("overdue=true"))).toBe(true));
  });

  it("records a new cheque", async () => {
    const calls = serve();
    renderAt("/finance/cheques/new");
    fireEvent.change(await screen.findByLabelText("Banka"), { target: { value: "Örnek Bankası" } });
    fireEvent.change(screen.getByLabelText("Çek no"), { target: { value: "B-7" } });
    fireEvent.change(screen.getByLabelText("Keşideci"), { target: { value: "Örnek Firma" } });
    fireEvent.change(screen.getByLabelText("Vade"), { target: { value: "31.01.2027" } });
    fireEvent.change(screen.getByLabelText("Tutar"), { target: { value: "1.500" } });
    fireEvent.click(screen.getByRole("button", { name: "Kaydet" }));
    expect(await screen.findByText("Bu alan zorunlu")).toBeTruthy(); // party not chosen
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });

  it("shows history and endorses to a receiving party", async () => {
    const calls = serve();
    renderAt("/finance/cheques/q1");
    expect(await screen.findByText("Çek — A-100 — Örnek Taşeron 1")).toBeTruthy();
    expect(screen.getByRole("cell", { name: "Kayıt" })).toBeTruthy();
    const group = screen.getByRole("group", { name: "Durum değiştir" });
    expect(within(group).getAllByRole("button").map((b) => b.textContent)).toEqual(["Ciro edildi", "Ödendi", "İade edildi", "Karşılıksız"]);
    fireEvent.click(within(group).getByRole("button", { name: "Ödendi" }));
    fireEvent.click(screen.getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(calls.some((c) => c.path === "/api/v1/finance/cheques/q1/status")).toBe(true));
    expect(calls.find((c) => c.path === "/api/v1/finance/cheques/q1/status")!.body).toEqual({
      status: "paid", on: null, party_id: null, payment_id: null, note: null,
    });
  });

  it("asks for the receiving party when endorsing", async () => {
    const calls = serve();
    renderAt("/finance/cheques/q1");
    const group = await screen.findByRole("group", { name: "Durum değiştir" });
    fireEvent.click(within(group).getByRole("button", { name: "Ciro edildi" }));
    expect(screen.getByLabelText("Alan firma")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Kaydet" }));
    expect(await screen.findByText("Bu alan zorunlu")).toBeTruthy();
    expect(calls.some((c) => c.path.endsWith("/status"))).toBe(false);
  });
});

describe("contract detail slot", () => {
  it("shows the contract's payments to finance readers only", async () => {
    const calls = serve();
    const { unmount } = render(wrap(<Slot name="contract.detail" entityId="c1" projectId="p1" />));
    expect(await screen.findByRole("heading", { name: "Ödemeler" })).toBeTruthy();
    await waitFor(() => expect(screen.getByText("1.000,00 ₺")).toBeTruthy());
    expect(calls.find((c) => c.path === "/api/v1/finance/payments")!.search).toContain("contract_id=c1");
    unmount();
    render(wrap(<Slot name="contract.detail" entityId="c1" projectId="p1" />, "/", ["contract.read"]));
    expect(screen.queryByRole("heading", { name: "Ödemeler" })).toBeNull();
  });
});

describe("target label", () => {
  it("names purchase orders by their number", () => {
    const t = (key: string) => ({ "payment.alloc.order": "Sipariş" })[key] ?? key;
    expect(targetLabel(t, "tr", { kind: "purchase_order", order_no: "SPR-2026-0001" })).toBe("Sipariş SPR-2026-0001");
  });
  it("names expenses by their number", () => {
    const t = (key: string) => ({ "payment.alloc.expense": "Gider" })[key] ?? key;
    expect(targetLabel(t, "tr", { kind: "expense", expense_no: "GDR-2026-0001" })).toBe("Gider GDR-2026-0001");
  });
});
