import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { DesignProvider, formatMoney } from "@/design";
import { I18nProvider } from "@/i18n";

import { ProjectProvider } from "../project";
import { Dashboard } from "./Dashboard";

const json = (body: unknown) =>
  new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });

const ME = {
  id: "u1",
  email: "kullanici@example.com",
  display_name: "Örnek Kullanıcı",
  totp_enabled: false, has_password: true, must_change_password: false,
  locale: null,
  org_id: "o1",
  permissions: [],
  project_permissions: {}, recovery_codes_left: 0,
};
const W = (key: string, size: string, isDefault = true) => ({
  key,
  module: "contract",
  permission: "contract.read",
  size,
  default: isDefault,
});
const WIDGETS = [
  W("contract.totals", "full"),
  W("contract.monthly", "half"),
  W("contract.by_unit", "half"),
  W("contract.warnings", "full"),
];

const money = (n: string) => n;
const TOTALS = {
  contracts: 3,
  overdue: 1,
  completion: "0.4523",
  current_amount: money("24900000.00"),
  total_gross: money("11262270.45"),
  remaining: money("13637729.55"),
  total_retention: "0.00",
  total_overhead: "0.00",
  total_stamp: "0.00",
  total_other: "0.00",
  other_deductions: "0.00",
  advance_paid: "0.00",
  advance_offset: "0.00",
  remaining_advance: "0.00",
  barter_deducted: "0.00",
  remaining_barter: "0.00",
  total_payable: money("10987654.32"),
  claim_payments: money("5000000.01"),
  remaining_debt: money("5987654.31"),
};
const SUMMARY = {
  project_id: "p1",
  basis: "approved",
  today: "2026-12-09",
  group_by: "unit",
  totals: TOTALS,
  groups: [
    { ...TOTALS, key: "u1", label: "Örnek Birim A", current_amount: "14900000.00", total_gross: "7262270.40" },
    { ...TOTALS, key: null, label: "", current_amount: "10000000.00", total_gross: "4000000.05" },
  ],
};
const MONTHLY = {
  project_id: "p1",
  basis: "approved",
  months: [
    { month: "2026-10", claims: 2, gross: "4000000.05", total_deductions: "100.00", vat: "0.00", payable: "3999900.05" },
    { month: "2026-11", claims: 1, gross: "7262270.40", total_deductions: "0.00", vat: "0.00", payable: "6987754.27" },
  ],
};
const WARNINGS = {
  project_id: "p1",
  basis: "approved",
  today: "2026-12-09",
  contracts: [{ contract_id: "c9", number: "12", party: "Örnek Taşeron 1", codes: ["duration_overdue"] }],
};

function serve() {
  const seen: URL[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const url = new URL(request.url);
      seen.push(url);
      const body = {
        "/api/v1/contract/summary": SUMMARY,
        "/api/v1/contract/summary/monthly": MONTHLY,
        "/api/v1/contract/warnings": WARNINGS,
      }[url.pathname];
      return json(body ?? {});
    }),
  );
  return seen;
}

function renderDashboard(widgets = WIDGETS) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <I18nProvider>
        <DesignProvider theme="light">
          <ProjectProvider projects={[{ id: "p1", code: "P-01", name: "Örnek Proje", permissions: ["contract.read"] }]}>
            <MemoryRouter>
              <Dashboard me={ME} widgets={widgets} />
            </MemoryRouter>
          </ProjectProvider>
        </DesignProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
}

const tr = (v: string) => formatMoney(v, "tr", "₺");

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe("dashboard", () => {
  it("shows the API figures exactly: totals, chart tables and warnings", async () => {
    const seen = serve();
    renderDashboard();

    const totals = await screen.findByText(tr("24900000.00"));
    const tile = totals.closest("dl")!;
    for (const v of ["11262270.45", "13637729.55", "10987654.32", "5000000.01", "5987654.31"]) {
      expect(within(tile).getByText(tr(v))).toBeTruthy();
    }
    expect(within(tile).getByText("%45,23")).toBeTruthy();

    // Table views of both charts carry the Decimal strings, formatted, never re-computed.
    const tableTabs = screen.getAllByRole("tab", { name: "Tablo" });
    for (const tab of tableTabs) fireEvent.mouseDown(tab);
    const tables = await screen.findAllByRole("table");
    const monthly = tables[0]!;
    expect(within(monthly).getByText("Eki 2026")).toBeTruthy();
    expect(within(monthly).getByText(tr("3999900.05"))).toBeTruthy();
    expect(within(monthly).getByText(tr("6987754.27"))).toBeTruthy();
    const units = tables[1]!;
    expect(within(units).getByText("Örnek Birim A")).toBeTruthy();
    expect(within(units).getByText("Birimsiz")).toBeTruthy();
    expect(within(units).getByText(tr("7262270.40"))).toBeTruthy();

    expect(await screen.findByText("Sözleşme süresi doldu")).toBeTruthy();
    const report = screen.getByRole("link", { name: "Takip listesi (Excel)" });
    const url = new URL(report.getAttribute("href")!, "http://x");
    expect(url.pathname).toBe("/api/v1/contract/report.xlsx");
    expect(url.searchParams.get("basis")).toBe("approved");
    expect(url.searchParams.get("project_id")).toBe("p1");
    const link = screen.getByRole("link", { name: "12" });
    expect(link.getAttribute("href")).toBe("/contract/c9");

    // One summary request serves both the totals and the unit tiles.
    expect(seen.filter((u) => u.pathname === "/api/v1/contract/summary")).toHaveLength(1);
    const summary = seen.find((u) => u.pathname === "/api/v1/contract/summary")!;
    expect(summary.searchParams.get("basis")).toBe("approved");
    expect(summary.searchParams.get("group_by")).toBe("unit");
    expect(summary.searchParams.get("today")).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });

  it("refetches with the chosen basis and date", async () => {
    const seen = serve();
    renderDashboard();
    await screen.findByText(tr("24900000.00"));

    const date = screen.getByLabelText("Hesap tarihi");
    fireEvent.focus(date);
    fireEvent.change(date, { target: { value: "31.12.2026" } });
    await waitFor(() =>
      expect(seen.some((u) => u.pathname === "/api/v1/contract/warnings" && u.searchParams.get("today") === "2026-12-31")).toBe(true),
    );
    expect(seen.some((u) => u.pathname === "/api/v1/contract/summary" && u.searchParams.get("today") === "2026-12-31")).toBe(true);
  });

  it("follows the role default and remembers the user's layout", async () => {
    serve();
    renderDashboard([W("contract.totals", "full"), W("contract.warnings", "full", false)]);
    await screen.findByText(tr("24900000.00"));
    expect(screen.queryByRole("heading", { name: "Uyarılar" })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Pano düzeni" }));
    fireEvent.click(await screen.findByRole("checkbox", { name: "Uyarılar" }));
    expect(await screen.findByRole("heading", { name: "Uyarılar" })).toBeTruthy();
    fireEvent.click(screen.getByRole("checkbox", { name: "Sözleşme toplamları" }));
    await waitFor(() => expect(screen.queryByRole("heading", { name: "Sözleşme toplamları" })).toBeNull());
    expect(JSON.parse(localStorage.getItem("buildowl.dashboard")!)).toEqual({
      "contract.warnings": true,
      "contract.totals": false,
    });
  });

  it("falls back to the welcome page without tiles", () => {
    serve();
    renderDashboard([]);
    expect(screen.getByText("Hoş geldiniz, Örnek Kullanıcı")).toBeTruthy();
  });
});
