import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ToastProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import { DocumentHeader, type DocumentOut } from "./DocumentHeader";

const DOC: DocumentOut = {
  id: "d1",
  doc_type: "contract.claim",
  entity_id: "e1",
  project_id: "p1",
  number: null,
  status: "pending",
  status_note: null,
  tags: [],
  amount: "150000.00",
  amount_hidden: false,
  created_by: null,
  submitted_by: null,
  submitted_at: null,
  approved_by: null,
  approved_at: null,
  updated_at: "2026-12-09T09:00:00Z",
  steps: [{ sequence: 1, role_ids: [], status: "pending", decided_by: null, on_behalf_of: null, decided_at: null, note: null }],
  actions: ["approve", "return", "cancel", "comment"],
};

function setup(doc: DocumentOut = DOC) {
  const requests: Request[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      requests.push(request.clone());
      if (new URL(request.url).pathname.endsWith("/cancel")) {
        return new Response(JSON.stringify({ detail: { code: "forbidden" } }), { status: 403, headers: { "Content-Type": "application/json" } });
      }
      return new Response(JSON.stringify({ ...doc, status: "approved", number: "HAK-2026-0001", actions: ["comment"] }), {
        headers: { "Content-Type": "application/json" },
      });
    }),
  );
  const changed = vi.fn();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <I18nProvider>
        <ToastProvider>
          <DocumentHeader title="Hakediş" document={doc} onChanged={changed} />
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
  return { requests, changed };
}

afterEach(() => vi.unstubAllGlobals());

describe("DocumentHeader", () => {
  it("shows status, steps and only server-allowed actions", () => {
    setup();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toContain("Numara onayda verilir");
    expect(screen.getByRole("list", { name: "Onay adımları" }).textContent).toContain("1. adım");
    const bar = screen.getByRole("toolbar", { name: "Belge işlemleri" });
    expect(within(bar).getAllByRole("button").map((b) => b.textContent)).toEqual(["Onayla", "Reddet", "İptal et"]);
  });

  it("approves with an optional note and an idempotency key", async () => {
    const { requests, changed } = setup();
    fireEvent.click(screen.getByRole("button", { name: "Onayla" }));
    const dialog = await screen.findByRole("dialog");
    fireEvent.change(within(dialog).getByRole("textbox"), { target: { value: "uygundur" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Onayla" }));
    await waitFor(() => expect(changed).toHaveBeenCalled());
    const sent = requests[0]!;
    expect(new URL(sent.url).pathname).toBe("/api/v1/documents/d1/approve");
    expect(sent.headers.get("Idempotency-Key")).toMatch(/[0-9a-f-]{36}/);
    expect(await sent.json()).toEqual({ note: "uygundur" });
    expect(await screen.findByText("Onaylandı")).toBeTruthy();
  });

  it("requires a reason and shows server errors", async () => {
    setup();
    fireEvent.click(screen.getByRole("button", { name: "İptal et" }));
    const dialog = await screen.findByRole("dialog");
    const confirm = within(dialog).getByRole("button", { name: "İptal et" });
    expect((confirm as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(within(dialog).getByRole("textbox"), { target: { value: "yanlış firma" } });
    fireEvent.click(confirm);
    expect(await within(dialog).findByText("Bu işlem için yetkiniz yok")).toBeTruthy();
  });
});
