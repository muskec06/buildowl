import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ToastProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import { AdminApprovalRules, ruleProblems } from "./ApprovalRules";
import { AdminCostCodes } from "./CostCodes";
import { AdminModules } from "./Modules";
import { AdminSettings } from "./Settings";

const json = (body: unknown, status = 200) =>
  new Response(status === 204 ? null : JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const none = { minimum: "0", maximum: null, project: true, org_value: null, project_value: null };
const SETTINGS = [
  { ...none, key: "rate.stamp", module: "contract", kind: "rate", default: "0.00948" },
  { ...none, key: "rate.vat", module: "contract", kind: "rate", default: "0.2", org_value: "0.1" },
  { ...none, key: "assistant.enabled", module: "assistant", kind: "bool", default: "0" },
  { ...none, key: "ops.errors_max_24h", module: "core", kind: "int", default: "20" },
];
const CODES = [
  { id: "c1", parent_id: null, code: "INS", name: "Örnek inşaat" },
  { id: "c2", parent_id: "c1", code: "INS.1", name: "Örnek kaba" },
  { id: "c3", parent_id: "c2", code: "INS.1.1", name: "Örnek beton" },
  { id: "c4", parent_id: null, code: "ELK", name: "Örnek elektrik" },
];
const PLAN = {
  doc_type: "contract.claim", label_key: "contract.doc.claim", has_amount: true,
  roles: [{ code: "approver", name: "x" }, { code: "admin", name: "y" }],
  rules: [{ sequence: 1, role: "approver", min_amount: null, max_amount: "1000.00" }],
};
type Call = { method: string; path: string; body: unknown };

function show(ui: ReactNode, answers: Record<string, () => Response> = {}) {
  const calls: Call[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const path = new URL(request.url).pathname.replace("/api/v1", "");
      const text = request.method === "GET" ? "" : await request.text();
      calls.push({ method: request.method, path, body: text ? JSON.parse(text) : undefined });
      const answer = answers[`${request.method} ${path}`];
      if (answer) return answer();
      if (request.method !== "GET") return json(null, 204);
      if (path === "/admin/settings") return json(SETTINGS);
      if (path === "/admin/modules") return json([{ name: "contract", label_key: "contract.title", enabled: true }]);
      if (path === "/admin/approval-rules") return json([PLAN]);
      if (path === "/cost-codes") return json(CODES);
      return json([]);
    }),
  );
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <I18nProvider>
        <ToastProvider>{ui}</ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
  return calls;
}
const press = async (name: string) => fireEvent.click(await screen.findByRole("button", { name }));
const writes = (calls: Call[]) => calls.filter((c) => c.method !== "GET");

afterEach(() => vi.unstubAllGlobals());

describe("settings", () => {
  it("shows rates as percentages and sends the fraction", async () => {
    const calls = show(<AdminSettings />);
    expect(await screen.findByText("%0,948")).toBeTruthy();
    expect(screen.getByText("%10")).toBeTruthy();
    await press("Düzenle — Damga vergisi");
    const input = await screen.findByLabelText("Değer");
    expect((input as HTMLInputElement).value).toBe("0,948");
    fireEvent.change(input, { target: { value: "120" } });
    await press("Kaydet");
    expect(await screen.findByText("%0 ile %100 arasında olmalı")).toBeTruthy();
    fireEvent.change(input, { target: { value: "0,759" } });
    await press("Kaydet");
    await waitFor(() => expect(writes(calls)[0]?.body).toEqual({ key: "rate.stamp", value: "0.00759", project_id: null }));
  });

  it("goes back to the default", async () => {
    const calls = show(<AdminSettings />);
    await press("Düzenle — KDV");
    await press("Varsayılana dön (%20)");
    await waitFor(() => expect(writes(calls)[0]?.body).toEqual({ key: "rate.vat", value: null, project_id: null }));
  });

  it("switches a yes/no setting", async () => {
    const calls = show(<AdminSettings />);
    await press("Düzenle — Asistan açık");
    fireEvent.click(await screen.findByRole("checkbox", { name: "Asistan açık" }));
    await press("Kaydet");
    await waitFor(() => expect(writes(calls)[0]?.body).toMatchObject({ key: "assistant.enabled", value: "1" }));
  });
});

describe("modules", () => {
  it("asks before switching off", async () => {
    const calls = show(<AdminModules />);
    await press("Kapat — Sözleşme ve hakediş");
    const dialog = await screen.findByRole("dialog");
    expect(writes(calls)).toEqual([]);
    fireEvent.click(within(dialog).getByRole("button", { name: "Modülü kapat" }));
    await waitFor(() => expect(writes(calls)[0]?.body).toEqual({ name: "contract", enabled: false }));
  });
});

describe("cost codes", () => {
  it("keeps a root at the top level", async () => {
    const calls = show(<AdminCostCodes />);
    await press("Düzenle — INS");
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).queryByLabelText("Üst kayıt")).toBeNull();
    fireEvent.change(within(dialog).getByLabelText("Ad"), { target: { value: "Örnek yeni ad" } });
    await press("Kaydet");
    await waitFor(() => expect(writes(calls)[0]).toEqual({ method: "PATCH", path: "/cost-codes/c1", body: { code: "INS", name: "Örnek yeni ad" } }));
  });

  it("says why a code in use stays", async () => {
    show(<AdminCostCodes />, { "DELETE /cost-codes/c2": () => json({ detail: { code: "in_use" } }, 409) });
    await press("Sil — INS.1");
    expect(await screen.findByText(/Kullanılıyor/)).toBeTruthy();
  });
});

describe("approval rules", () => {
  it("shows the plan and refuses an unfinished rule", async () => {
    const calls = show(<AdminApprovalRules />);
    expect(await screen.findByText(/1\.000,00 ₺ tutarına kadar|₺1\.000,00 tutarına kadar/)).toBeTruthy();
    await press("Düzenle — Hakediş");
    await press("Kural ekle");
    await press("Kaydet");
    expect(await screen.findByText("Rol seçin")).toBeTruthy();
    fireEvent.click(screen.getAllByRole("button", { name: "Kuralı kaldır" })[1]!);
    await press("Kaydet");
    await waitFor(() => expect(writes(calls)[0]?.body).toEqual({ doc_type: "contract.claim", rules: PLAN.rules }));
  });

  it("finds duplicates and reversed limits", () => {
    const rule = { sequence: 1, role: "admin", min: "", max: "", valid: { min: true, max: true } };
    const found = ruleProblems([{ ...rule, id: 0 }, { ...rule, id: 1 }, { ...rule, id: 2, sequence: 2, min: "10", max: "10.00" }]);
    expect([...found]).toEqual([[1, "approval_rules.duplicate"], [2, "approval_rules.range"]]);
  });
});
