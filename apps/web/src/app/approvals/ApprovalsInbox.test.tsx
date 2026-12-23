import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ToastProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import { ContextPanel } from "../ContextPanel";
import { ApprovalsInbox } from "./ApprovalsInbox";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const DOC = {
  id: "d1", doc_type: "contract.claim", entity_id: "k1", project_id: "p1", number: null, status: "pending",
  status_note: null, tags: [], amount: "150000.00", amount_hidden: false,
  summary: { subject: "S-01", party: "Örnek Taşeron", date: "2026-11-30" }, created_by: null, submitted_by: null,
  submitted_at: "2026-12-09T08:00:00Z", approved_by: null, approved_at: null, updated_at: "2026-12-09T08:00:00Z",
  steps: [{ sequence: 2, role_ids: [], status: "pending", decided_by: null, on_behalf_of: null, decided_at: null, note: null }],
  actions: ["approve", "return", "comment"],
};

function serve() {
  const writes: { path: string; body: unknown; key: string | null; type: string | null }[] = [];
  let decided = false;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const path = new URL(request.url).pathname;
      if (request.method === "POST") {
        const type = request.headers.get("Content-Type");
        const body = type?.includes("multipart") ? Object.fromEntries((await request.formData()).entries()) : await request.json();
        writes.push({ path, body, key: request.headers.get("Idempotency-Key"), type });
        decided = true;
        return json(path.startsWith("/api/v1/files") ? { id: "f1" } : DOC, path.startsWith("/api/v1/files") ? 201 : 200);
      }
      if (path === "/api/v1/approvals/pending") return json(decided ? [] : [DOC]);
      if (path === "/api/v1/shell")
        return json({ modules: [], menu: [], projects: [{ id: "p1", code: "P-01", name: "Örnek Proje", permissions: [] }], permissions: [], document_types: [{ code: "contract.claim", label_key: "contract.doc.claim", web_path: "/contract/claims/{entity_id}" }] });
      return json([]);
    }),
  );
  return writes;
}

function wrap(ui: React.ReactNode) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <I18nProvider>
        <ToastProvider>
          <MemoryRouter>{ui}</MemoryRouter>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("approvals inbox", () => {
  it("links each document to its screen and approves with a note", async () => {
    const writes = serve();
    wrap(<ApprovalsInbox />);
    const link = await screen.findByRole("link", { name: "Hakediş — Örnek Taşeron — 30.11.2026" });
    expect(link.getAttribute("href")).toBe("/contract/claims/k1");
    expect(screen.getByText("S-01")).toBeTruthy();
    expect(screen.getByText(/Örnek Proje .* 2\. adım/)).toBeTruthy();
    expect(screen.getByText("150.000,00 ₺")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Onayla" }));
    const dialog = await screen.findByRole("dialog");
    expect(dialog.textContent).toContain("Örnek Taşeron");
    fireEvent.change(within(dialog).getByRole("textbox"), { target: { value: "uygun" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "Onayla" }));
    await waitFor(() => expect(writes).toHaveLength(1));
    expect(writes[0]).toMatchObject({ path: "/api/v1/documents/d1/approve", body: { note: "uygun" } });
    expect(writes[0]!.key).toMatch(/[0-9a-f-]{36}/);
    expect(await screen.findByText("Onayınızı bekleyen belge yok")).toBeTruthy();
  });

  it("requires a reason to return", async () => {
    serve();
    wrap(<ApprovalsInbox />);
    fireEvent.click(await screen.findByRole("button", { name: "Reddet" }));
    const dialog = await screen.findByRole("dialog");
    expect((within(dialog).getByRole("button", { name: "Reddet" }) as HTMLButtonElement).disabled).toBe(true);
  });
});

describe("context panel", () => {
  it("tells the history in words, with who did it, and leaves technical rows out", async () => {
    const row = (event: string | null, at: string, extra = {}) => ({
      at, user_id: "u1", user_name: "Örnek Kullanıcı", action: "update", event, note: null, entity: "core_document", changes: {}, ...extra,
    });
    vi.stubGlobal(
      "fetch",
      vi.fn(async (request: Request) =>
        json(
          new URL(request.url).pathname.endsWith("/history")
            ? [
                row("created", "2026-12-09T08:00:00Z"),
                row(null, "2026-12-09T08:00:00Z"),
                row("edited", "2026-12-09T08:10:01Z"),
                row("edited", "2026-12-09T08:10:02Z"),
                row("returned", "2026-12-09T09:00:00Z", { note: "Miktar eksik" }),
              ]
            : [],
        ),
      ),
    );
    wrap(<ContextPanel documentId="d1" />);
    const items = await screen.findAllByRole("listitem");
    expect(items.map((i) => i.querySelector("p")!.textContent)).toEqual(["Oluşturuldu", "Düzenlendi", "Düzeltme için geri gönderildi"]);
    expect(items[2]!.textContent).toContain("Örnek Kullanıcı");
    expect(items[2]!.textContent).toContain("Miktar eksik");
  });

  it("writes a comment where the server allows one", async () => {
    const writes = serve();
    wrap(<ContextPanel documentId="d1" canComment />);
    fireEvent.mouseDown(screen.getByRole("tab", { name: "Yorumlar" }));
    fireEvent.change(await screen.findByRole("textbox", { name: "Yorum yaz" }), { target: { value: " Ekler tamam " } });
    fireEvent.click(screen.getByRole("button", { name: "Gönder" }));
    await waitFor(() => expect(writes).toHaveLength(1));
    expect(writes[0]).toMatchObject({ path: "/api/v1/documents/d1/comments", body: { body: "Ekler tamam" } });
  });

  it("uploads a file as multipart with the document id", async () => {
    const writes = serve();
    wrap(<ContextPanel documentId="d1" />);
    fireEvent.mouseDown(screen.getByRole("tab", { name: "Ekler" }));
    const input = await screen.findByLabelText("Dosya ekle", { selector: "input" });
    const file = new File(["%PDF-1.4"], "fatura.pdf", { type: "application/pdf" });
    fireEvent.change(input, { target: { files: [file] } });
    await waitFor(() => expect(writes).toHaveLength(1));
    expect(writes[0]!.path).toBe("/api/v1/files");
    expect(writes[0]!.type).toContain("multipart/form-data");
    expect((writes[0]!.body as Record<string, unknown>).document_id).toBe("d1");
  });
});
