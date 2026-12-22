import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { emptyViewState } from "@/design";
import { I18nProvider } from "@/i18n";

import { useCursorList, useSavedViews, useServerView } from "./views";

const json = (body: unknown, status = 200) =>
  new Response(status === 204 ? null : JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

afterEach(() => vi.unstubAllGlobals());

describe("useSavedViews", () => {
  it("lists, applies, saves and deletes views", async () => {
    const stored = { id: "v1", list_key: "demo.list", name: "Benim", state: { filter: "abc", hidden: ["x"] }, updated_at: "2026-12-09T10:00:00Z" };
    const calls: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (request: Request) => {
        calls.push(`${request.method} ${new URL(request.url).pathname}`);
        if (request.method === "PUT") return json({ ...stored, ...(await request.json()) });
        if (request.method === "DELETE") return json(null, 204);
        return json([stored]);
      }),
    );
    const { result } = renderHook(() => useSavedViews("demo.list"), { wrapper });
    await waitFor(() => expect(result.current.views).toHaveLength(1));

    act(() => result.current.apply("v1"));
    expect(result.current.state).toEqual({ sorting: [], filter: "abc", hidden: ["x"] });

    act(() => result.current.setState({ ...result.current.state, filter: "yeni" }));
    await act(() => result.current.save.mutateAsync("Benim"));
    expect(result.current.current).toBe("v1");

    await act(() => result.current.remove.mutateAsync("v1"));
    expect(result.current.current).toBeNull();
    expect(calls).toContain("PUT /api/v1/views");
    expect(calls).toContain("DELETE /api/v1/views/v1");
  });
});

describe("useCursorList", () => {
  it("follows next_cursor until the last page", async () => {
    const pages: Record<string, { items: number[]; next_cursor: string | null }> = {
      start: { items: [1, 2], next_cursor: "c2" },
      c2: { items: [3], next_cursor: null },
    };
    const fetchPage = vi.fn(async (cursor: string | undefined) => pages[cursor ?? "start"]!);
    const { result } = renderHook(() => useCursorList(["demo"], fetchPage), { wrapper });
    await waitFor(() => expect(result.current.rows).toEqual([1, 2]));
    expect(result.current.hasMore).toBe(true);
    act(() => result.current.onLoadMore());
    await waitFor(() => expect(result.current.rows).toEqual([1, 2, 3]));
    expect(result.current.hasMore).toBe(false);
    expect(fetchPage).toHaveBeenLastCalledWith("c2");
  });

  it("asks the server for each filter and sort, keeping the rows until the answer", async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={client}>
        <I18nProvider>{children}</I18nProvider>
      </QueryClientProvider>
    );
    let answer: (page: { items: string[]; next_cursor: null }) => void = () => {};
    const fetchPage = vi.fn(() => new Promise<{ items: string[]; next_cursor: null }>((r) => (answer = r)));
    const { result, rerender } = renderHook(
      ({ state, project }) => {
        const view = useServerView(state);
        return { view, list: useCursorList(["demo", project], fetchPage, { view }) };
      },
      { wrapper, initialProps: { state: emptyViewState, project: "a" } },
    );
    await act(async () => answer({ items: ["a1", "a2"], next_cursor: null }));
    await waitFor(() => expect(result.current.list.rows).toEqual(["a1", "a2"]));

    const state = { ...emptyViewState, filter: " a2 ", sorting: [{ id: "gross", desc: true }] };
    rerender({ state, project: "a" });
    expect(result.current.list).toMatchObject({ rows: ["a1", "a2"], refreshing: true, loading: false });
    await waitFor(() => expect(result.current.view).toEqual({ q: "a2", sort: ["gross:desc"], lang: "tr" }));
    await act(async () => answer({ items: ["a2"], next_cursor: null }));
    await waitFor(() => expect(result.current.list).toMatchObject({ rows: ["a2"], refreshing: false }));

    // Another project's rows never stand in.
    rerender({ state, project: "b" });
    expect(result.current.list).toMatchObject({ rows: [], loading: true });
  });
});
