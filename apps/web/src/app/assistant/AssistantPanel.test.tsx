import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ToastProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import { AssistantPanel } from "./AssistantPanel";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const USAGE = {
  enabled: true, available: true, day: "2026-12-13", user_questions: 1, user_limit: 30,
  org_questions: 4, org_limit: 300, input_tokens: 70, output_tokens: 20,
};

function wrap(onClose = () => {}) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <I18nProvider>
        <ToastProvider>
          <MemoryRouter>
            <AssistantPanel projectId="p-1" screenLabel={(p) => (p === "/" ? "Nakit akışı" : p)} onClose={onClose} />
          </MemoryRouter>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
}

function ask(text: string) {
  fireEvent.change(screen.getByLabelText("Soru"), { target: { value: text } });
  fireEvent.click(screen.getByRole("button", { name: "Sor" }));
}

afterEach(() => vi.unstubAllGlobals());

describe("assistant panel", () => {
  it("shows the answer, its source screen and unverified numbers", async () => {
    const bodies: unknown[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (request: Request) => {
        bodies.push(await request.json());
        return json({
          answer: "Örnek Taşeron 1 için açık borç 103.552,00 TL; ayrıca 999,00 TL.",
          tools: [{ name: "finance.cash_flow", web_path: "/" }],
          unverified: ["999,00"], truncated: [], stopped: false, usage: USAGE,
        });
      }),
    );
    wrap();
    expect(screen.getByText("Projeniz hakkında soru sorun")).toBeTruthy();
    ask("Açık borç ne kadar?");
    expect(await screen.findByText(/açık borç 103\.552,00 TL/)).toBeTruthy();
    expect(screen.getByText("Açık borç ne kadar?")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Nakit akışı" }).getAttribute("href")).toBe("/");
    expect(screen.getByText("Ekran verisinde bulunamayan rakam: 999,00")).toBeTruthy();
    expect(screen.getByText("Bugün 1/30 soru")).toBeTruthy();
    expect(bodies[0]).toEqual({ question: "Açık borç ne kadar?", project_id: "p-1", history: [] });

    ask("Ya geçen ay?");
    await screen.findByText("Ya geçen ay?");
    await vi.waitFor(() => expect(bodies.length).toBe(2));
    expect((bodies[1] as { history: unknown[] }).history).toEqual([
      { role: "user", text: "Açık borç ne kadar?" },
      { role: "assistant", text: "Örnek Taşeron 1 için açık borç 103.552,00 TL; ayrıca 999,00 TL." },
    ]);
  });

  it("explains a reached limit and closes", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => json({ detail: { code: "assistant_limit_user" } }, 429)));
    const onClose = vi.fn();
    wrap(onClose);
    ask("Borç?");
    expect((await screen.findByRole("alert")).textContent).toBe("Bugünkü soru sınırınıza ulaştınız");
    fireEvent.click(screen.getByRole("button", { name: "Asistanı kapat" }));
    expect(onClose).toHaveBeenCalled();
  });
});
