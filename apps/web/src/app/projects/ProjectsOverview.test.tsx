import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, expect, it, vi } from "vitest";

import { ToastProvider } from "@/design";
import { I18nProvider } from "@/i18n";

import { ProjectProvider, useProject } from "../project";
import { ProjectsOverview } from "./ProjectsOverview";

const json = (body: unknown) => new Response(JSON.stringify(body), { headers: { "Content-Type": "application/json" } });
const metric = (key: string, kind: string, value: unknown, alert = false) => ({ key, kind, value, alert });
const ROWS = [
  { id: "p1", code: "P1", name: "Örnek Bir", metrics: [metric("contract.overview.debt", "money", "1234.50"), metric("contract.overview.warnings", "count", 0)] },
  { id: "p2", code: "P2", name: "Örnek İki", metrics: [
    metric("contract.overview.debt", "money", null), metric("contract.overview.warnings", "count", 3, true),
    metric("schedule.overview.actual", "percent", "42.86", true),
  ] },
];

afterEach(() => vi.unstubAllGlobals());

function Home() {
  return <p>seçili {useProject().current?.code}</p>;
}

it("puts the projects side by side and opens one", async () => {
  vi.stubGlobal("fetch", vi.fn(async (request: Request) => json(ROWS.find((r) => new URL(request.url).pathname === `/api/v1/shell/projects/${r.id}/overview`)?.metrics ?? [])));
  const projects = ROWS.map((r) => ({ id: r.id, code: r.code, name: r.name, permissions: [] }));
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <I18nProvider>
        <ToastProvider>
          <ProjectProvider projects={projects}>
            <MemoryRouter initialEntries={["/projects"]}>
              <Routes>
                <Route path="/projects" element={<ProjectsOverview />} />
                <Route path="/" element={<Home />} />
              </Routes>
            </MemoryRouter>
          </ProjectProvider>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>,
  );
  const second = (await screen.findByText("Örnek İki")).closest("tr")!;
  const first = screen.getByText("Örnek Bir").closest("tr")!;
  expect(first.textContent).toContain("1.234,50");
  expect(within(first).getByText("—")).toBeTruthy(); // no plan in the first project
  expect(within(second).getByLabelText("Tutar yetkiniz yok")).toBeTruthy();
  expect(second.textContent).toContain("%42,86");
  expect(second.textContent).toContain("Dikkat: 3");
  fireEvent.click(screen.getByText("Örnek İki"));
  expect(await screen.findByText("seçili P2")).toBeTruthy();
});
