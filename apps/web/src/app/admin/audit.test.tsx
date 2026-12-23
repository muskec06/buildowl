import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";

import { I18nProvider } from "@/i18n";

import { AdminAudit } from "./Audit";

const json = (body: unknown) => new Response(JSON.stringify(body), { headers: { "Content-Type": "application/json" } });
const change = (field: string, old: string | null, now: string | null) => ({ field, old, new: now });
const ENTRY = {
  id: 2, at: "2026-12-23T07:00:00Z", user: "Örnek Yönetici", project: "Örnek Proje", action: "update", entity: "core_party", entity_id: "p1",
  subject: "Örnek Firma", path: null, changes: [change("phone", "1", "2"), change("name", null, "Yeni"), change("bilinmeyen", "a", "b")],
};

afterEach(() => vi.unstubAllGlobals());

it("shows who changed what, narrows and pages", async () => {
  const asked: URL[] = [];
  vi.stubGlobal("fetch", vi.fn(async (request: Request) => {
    const url = new URL(request.url);
    if (url.pathname === "/api/v1/admin/users") return json([{ id: "u1", display_name: "Örnek Yönetici" }]);
    if (url.pathname === "/api/v1/admin/audit/types") return json({ entities: ["core_user", "core_party"] });
    asked.push(url);
    if (url.searchParams.get("cursor")) return json({ items: [{ ...ENTRY, id: 1, user: null, action: "login_failed", subject: "Eski kayıt", changes: [] }], next_cursor: null });
    return json({ items: [ENTRY], next_cursor: "sonraki" });
  }));
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <I18nProvider>
        <MemoryRouter>
          <AdminAudit />
        </MemoryRouter>
      </I18nProvider>
    </QueryClientProvider>,
  );
  const table = await screen.findByRole("table", { name: "Denetim kaydı" });
  expect(table.textContent).toContain("Değiştirdi");
  expect(table.textContent).toContain("Örnek Firma · Örnek Proje");
  expect(table.textContent).toContain("Telefon: 1 → 2; Ad: Yeni · 1 alan daha");

  fireEvent.click(within(table).getByRole("button", { name: /Telefon/ }));
  const dialog = await screen.findByRole("dialog");
  expect(within(dialog).getByText("bilinmeyen")).toBeTruthy(); // no label: the column itself
  fireEvent.click(within(dialog).getAllByRole("button", { name: "Kapat" })[0]!);

  fireEvent.click(await screen.findByRole("button", { name: "Daha fazla yükle" }));
  await screen.findByText("Giriş başarısız");
  expect(screen.getByText("Sistem")).toBeTruthy();
  expect(asked.at(-1)!.searchParams.get("cursor")).toBe("sonraki");

  const from = screen.getByLabelText("Başlangıç");
  fireEvent.change(from, { target: { value: "01.12.2026" } });
  fireEvent.blur(from);
  await waitFor(() => expect(asked.at(-1)!.searchParams.get("date_from")).toBe("2026-12-01"));
  expect(screen.getByRole("link", { name: "Excel" }).getAttribute("href")).toContain("date_from=2026-12-01");
});
