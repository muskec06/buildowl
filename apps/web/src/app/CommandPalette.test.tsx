import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { I18nProvider } from "@/i18n";

import { CommandPalette } from "./CommandPalette";

const HIT = { kind: "supplier.search.firm", title: "Örnek İnşaat", detail: "1234567890", path: "/supplier/s1", project_id: null };

afterEach(() => vi.unstubAllGlobals());

it("offers matching records after the commands, asking once typing pauses", async () => {
  const asked: string[] = [];
  vi.stubGlobal("fetch", vi.fn(async (request: Request) => {
    asked.push(new URL(request.url).searchParams.get("q")!);
    return new Response(JSON.stringify([HIT]), { headers: { "Content-Type": "application/json" } });
  }));
  const onRecord = vi.fn();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <I18nProvider>
        <CommandPalette commands={[{ id: "a", label: "Örnek komut", run: vi.fn() }, { id: "b", label: "Başka", run: vi.fn() }]} onRecord={onRecord} />
      </I18nProvider>
    </QueryClientProvider>,
  );
  fireEvent.keyDown(window, { key: "k", ctrlKey: true });
  const box = await screen.findByRole("combobox");
  fireEvent.change(box, { target: { value: "ö" } });
  fireEvent.change(box, { target: { value: "ör" } });
  fireEvent.change(box, { target: { value: "örnek" } });
  await waitFor(() => expect(screen.getAllByRole("option").length).toBe(2));
  expect(screen.getAllByRole("option").map((o) => o.textContent)).toEqual(["Örnek komut", "Örnek İnşaatFirma · 1234567890"]);
  expect(asked).toEqual(["örnek"]);
  fireEvent.keyDown(box, { key: "ArrowDown" });
  fireEvent.keyDown(box, { key: "Enter" });
  expect(onRecord).toHaveBeenCalledWith(HIT);
});
