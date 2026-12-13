import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ToastProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import { NotificationPreferences } from "../NotificationPreferences";
import { SystemStatus } from "./SystemStatus";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const STATUS = {
  version: "1.4.0", checked_at: "2026-12-13T07:00:00Z", database_ok: true, storage_ok: true,
  revision: "0026", head: "0027", backup_at: "2026-12-12T01:00:00Z", backup_bytes: 1288490189,
  backups_watched: true, disk_free_percent: { data: "8.5" }, errors_24h: 31,
  thresholds: { backup_max_age_hours: "26", disk_min_free_percent: "10", errors_max_24h: "20" },
  findings: [
    { code: "migration_pending", severity: "critical", subject: "0027" },
    { code: "disk_low", severity: "warning", subject: "data" },
  ],
};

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

describe("system status", () => {
  it("lists findings by severity and the server figures", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => json(STATUS)));
    wrap(<SystemStatus />);
    expect(await screen.findByText("Uygulanmamış veritabanı göçü var")).toBeTruthy();
    expect(screen.getByText("Kritik")).toBeTruthy();
    expect(screen.getByText("Disk alanı az")).toBeTruthy();
    expect(screen.getByText("1,2 GB")).toBeTruthy();
    expect(screen.getByText("%8,5")).toBeTruthy();
    expect(screen.getByText("31")).toBeTruthy();
    expect(screen.getByText("1.4.0")).toBeTruthy();
    expect(screen.getByText(/→ 0027/)).toBeTruthy();
  });

  it("says so when all is well", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => json({ ...STATUS, findings: [], head: "0026", backups_watched: false })));
    wrap(<SystemStatus />);
    expect(await screen.findByText("Sorun bulunmadı")).toBeTruthy();
    expect(screen.getByText("İzlenmiyor")).toBeTruthy();
  });
});

describe("notification preferences", () => {
  it("switches a kind off for one channel", async () => {
    const puts: unknown[] = [];
    let prefs: Record<string, Record<string, boolean>> = {
      "approval.pending": { in_app: true, email: true },
      "ops.alert": { in_app: true, email: true },
    };
    vi.stubGlobal(
      "fetch",
      vi.fn(async (request: Request) => {
        if (request.method === "PUT") {
          const body = (await request.json()) as { kind: string; channel: string; enabled: boolean };
          puts.push(body);
          prefs = { ...prefs, [body.kind]: { ...prefs[body.kind], [body.channel]: body.enabled } };
        }
        return json(prefs);
      }),
    );
    wrap(<NotificationPreferences />);
    const box = await screen.findByRole("checkbox", { name: "Sistem uyarısı — E-posta" });
    expect((box as HTMLInputElement).checked).toBe(true);
    fireEvent.click(box);
    await waitFor(() => expect(puts).toEqual([{ kind: "ops.alert", channel: "email", enabled: false }]));
    await waitFor(() => expect((screen.getByRole("checkbox", { name: "Sistem uyarısı — E-posta" }) as HTMLInputElement).checked).toBe(false));
    expect(screen.getByRole("columnheader", { name: "Uygulama içi" })).toBeTruthy();
  });
});
