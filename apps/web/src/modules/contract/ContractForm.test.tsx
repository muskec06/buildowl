import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ProjectProvider } from "@/app/project";
import { shiftDecimal, ToastProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import ContractRoutes from "./routes";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const CONTRACT = {
  id: "c1", project_id: "p1", number: "12", party_id: "f1", unit_id: null, contract_date: "2026-01-15",
  site_handover_date: null, end_date: "2027-03-31", amount: "1000.00", extra_work: "0.00", advance: "0.00",
  barter_amount: "0.00", special_terms: null, retention_rate: "0.050000", overhead_rate: null, vat_rate: "0.200000",
  withholding_rate: null, stamp_rate: "0.009480", document_id: "d1", number_series: null, status: "draft",
  changed_at: "2026-12-09T09:00:00Z",
};

function serve(write: (request: Request, body: Record<string, unknown>) => Response) {
  const writes: { method: string; path: string; body: Record<string, unknown>; key: string | null }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const path = new URL(request.url).pathname;
      if (request.method !== "GET") {
        const body = (await request.json()) as Record<string, unknown>;
        writes.push({ method: request.method, path, body, key: request.headers.get("Idempotency-Key") });
        return write(request, body);
      }
      if (path === "/api/v1/parties") return json([{ id: "f1", name: "Örnek Taşeron 1", roles: [] }]);
      if (path === "/api/v1/contract/contracts/c1") return json({ contract: CONTRACT, document: {}, summary: {} });
      return json([]);
    }),
  );
  return writes;
}

function renderAt(path: string) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <I18nProvider>
        <ToastProvider>
          <ProjectProvider projects={[{ id: "p1", code: "P-01", name: "Örnek Proje", permissions: ["contract.write"] }]}>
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

describe("shiftDecimal", () => {
  it("moves the point without floats", () => {
    expect(shiftDecimal("0.009480", 2)).toBe("0.948");
    expect(shiftDecimal("0.948", -2)).toBe("0.00948");
    expect(shiftDecimal("5", -2)).toBe("0.05");
    expect(shiftDecimal("0.200000", 2)).toBe("20");
    expect(shiftDecimal("12.50", 0)).toBe("12.5");
  });
});

describe("contract form", () => {
  it("validates, then creates with ratios and an idempotency key", async () => {
    const writes = serve(() => json({ ...CONTRACT, id: "c9" }, 201));
    renderAt("/contract/new");
    const save = await screen.findByRole("button", { name: "Kaydet" });
    fireEvent.click(save);
    expect((await screen.findAllByText("Bu alan zorunlu")).length).toBe(3); // number, party, amount
    expect(writes).toHaveLength(0);

    fireEvent.change(screen.getByLabelText("Sözleşme no"), { target: { value: "  77 " } });
    fireEvent.change(screen.getByLabelText("Sözleşme bedeli"), { target: { value: "1.250.000,5" } });
    fireEvent.change(screen.getByLabelText(/Damga vergisi/), { target: { value: "0,948" } });
    fireEvent.change(screen.getByLabelText(/Bitiş tarihi/), { target: { value: "31.03.2027" } });
    // the party picker is a Radix select: drive it from the keyboard
    const party = screen.getByLabelText("Firma");
    fireEvent.keyDown(party, { key: "Enter" });
    fireEvent.click(await screen.findByRole("option", { name: "Örnek Taşeron 1" }));
    fireEvent.click(save);

    await waitFor(() => expect(writes).toHaveLength(1));
    const { path, body, key } = writes[0]!;
    expect(path).toBe("/api/v1/contract/contracts");
    expect(key).toMatch(/[0-9a-f-]{36}/);
    expect(body).toMatchObject({
      project_id: "p1", number: "77", party_id: "f1", amount: "1250000.50", extra_work: "0.00",
      stamp_rate: "0.00948", retention_rate: null, end_date: "2027-03-31", contract_date: null,
    });
  });

  it("maps a duplicate number to the number field", async () => {
    serve(() => json({ detail: { code: "duplicate_number" } }, 409));
    renderAt("/contract/c1/edit");
    const number = await screen.findByLabelText("Sözleşme no");
    await waitFor(() => expect((number as HTMLInputElement).value).toBe("12"));
    fireEvent.change(number, { target: { value: "13" } });
    fireEvent.click(screen.getByRole("button", { name: "Kaydet" }));
    expect(await screen.findByText("Bu numara projede kullanılıyor")).toBeTruthy();
  });

  it("edits by sending only the changed fields", async () => {
    const writes = serve(() => json(CONTRACT));
    renderAt("/contract/c1/edit");
    await waitFor(() => expect((screen.getByLabelText(/Damga vergisi/) as HTMLInputElement).value).toBe("0,948"));
    fireEvent.change(screen.getByLabelText(/^KDV\(/), { target: { value: "10" } });
    fireEvent.click(screen.getByRole("button", { name: "Kaydet" }));
    await waitFor(() => expect(writes).toHaveLength(1));
    expect(writes[0]).toMatchObject({ method: "PATCH", path: "/api/v1/contract/contracts/c1", body: { vat_rate: "0.1" } });
  });

  it("corrects with a reason and lets the server number the revision", async () => {
    const writes = serve(() => json({ ...CONTRACT, id: "c2", number: "12/R1" }, 201));
    renderAt("/contract/c1/correct");
    const reason = await screen.findByLabelText("Gerekçe");
    expect(screen.getByText("Boş bırakılırsa otomatik: 12/R…")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Sözleşme bedeli"), { target: { value: "2000" } });
    fireEvent.click(screen.getByRole("button", { name: "Düzeltmeyi kaydet" }));
    expect(await screen.findByText("Bu alan zorunlu")).toBeTruthy();
    fireEvent.change(reason, { target: { value: "bedel hatalı" } });
    fireEvent.click(screen.getByRole("button", { name: "Düzeltmeyi kaydet" }));
    await waitFor(() => expect(writes).toHaveLength(1));
    expect(writes[0]).toMatchObject({
      path: "/api/v1/contract/contracts/c1/correct",
      body: { reason: "bedel hatalı", changes: { amount: "2000.00" } },
    });
  });
});
