import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ProjectProvider } from "@/app/project";
import { ToastProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import { ReportDraft, draftText, fileName } from "./ReportDraft";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const DRAFT = {
  title: "P-01 — Örnek Proje: 01.11.2026 – 30.11.2026 dönem raporu",
  period_from: "2026-11-01",
  period_to: "2026-11-30",
  summary: "Özet: 103.552,00.",
  unverified: ["7.000,00"],
  sections: [
    { key: "claims", title: "Hakedişler", web_path: "/contract", lines: ["2026-11: 1 hakediş; ödenecek 103.552,00 TL."] },
    { key: "cash", title: "Nakit", web_path: "/", lines: ["Açık borç 103.552,00 TL."] },
  ],
};
const USAGE = { enabled: true, available: true, day: "2026-12-13", user_questions: 0, user_limit: 30,
  org_questions: 0, org_limit: 300, input_tokens: 0, output_tokens: 0 };

function wrap() {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <I18nProvider>
        <ToastProvider>
          <ProjectProvider projects={[{ id: "p1", code: "P-01", name: "Örnek Proje", permissions: ["assistant.use"] }]}>
            <MemoryRouter>
              <ReportDraft />
            </MemoryRouter>
          </ProjectProvider>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("report draft", () => {
  it("builds a draft for the period and copies it", async () => {
    const posts: unknown[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (request: Request) => {
        if (request.url.endsWith("/usage")) return json(USAGE);
        posts.push(await request.json());
        return json(DRAFT);
      }),
    );
    const writeText = vi.fn(async () => {});
    Object.assign(navigator, { clipboard: { writeText } });
    wrap();
    fireEvent.click(await screen.findByLabelText("Asistan özeti ekle"));
    fireEvent.change(screen.getByLabelText("Dönem başı"), { target: { value: "01.11.2026" } });
    fireEvent.change(screen.getByLabelText("Dönem sonu"), { target: { value: "30.11.2026" } });
    fireEvent.click(screen.getByRole("button", { name: "Taslak oluştur" }));
    expect(await screen.findByText(DRAFT.title)).toBeTruthy();
    expect(posts[0]).toEqual({ project_id: "p1", period_from: "2026-11-01", period_to: "2026-11-30", summary: true });
    expect(screen.getByText("Taslak")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Hakedişler" }).getAttribute("href")).toBe("/contract");
    expect(screen.getByText("Ekran verisinde bulunamayan rakam: 7.000,00")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Kopyala" }));
    await vi.waitFor(() => expect(writeText).toHaveBeenCalledWith(draftText(DRAFT, "Özet")));
    expect(draftText(DRAFT, "Özet").split("\n\n")).toHaveLength(4);
  });

  it("shows the period error", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (request: Request) =>
        request.url.endsWith("/usage") ? json({ ...USAGE, enabled: false }) : json({ detail: { code: "invalid_period" } }, 422),
      ),
    );
    wrap();
    fireEvent.click(screen.getByRole("button", { name: "Taslak oluştur" }));
    expect((await screen.findByRole("alert")).textContent).toBe("Dönem sonu, dönem başından önce olamaz");
    expect(screen.queryByLabelText("Asistan özeti ekle")).toBeNull();
  });
});

describe("fileName", () => {
  it("keeps the Word file name ASCII", () => {
    expect(fileName("Örnek Proje — dönem raporu taslağı (İzmir)")).toBe("Ornek-Proje-donem-raporu-taslagi-Izmir");
    expect(fileName("—")).toBe("report");
  });
});
