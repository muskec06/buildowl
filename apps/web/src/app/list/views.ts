import { hashKey, useInfiniteQuery, useMutation, useQuery, useQueryClient, type InfiniteData, type QueryKey } from "@tanstack/react-query";
import { useCallback, useEffect, useState } from "react";

import { api, call } from "@/api/client";
import { emptyViewState, type TableViewState } from "@/design";
import { useI18n, type Locale } from "@/i18n";

/** A server page (core/api/common `Page[T]`). */
export interface PageOf<T> {
  items: T[];
  next_cursor?: string | null;
}

/** Text filter and sort the server applies (core/listing.py `ListView`). */
export interface ServerView {
  q?: string;
  sort?: string[];
  lang: Locale;
}

const TYPING_MS = 250;

/** The part of a table state the server answers; typing is passed on after a short pause. */
export function useServerView(state: TableViewState): ServerView {
  const { locale } = useI18n();
  const typed = state.filter.trim();
  const [text, setText] = useState(typed);
  useEffect(() => {
    const timer = setTimeout(() => setText(typed), typed ? TYPING_MS : 0);
    return () => clearTimeout(timer);
  }, [typed]);
  return {
    q: (typed && text) || undefined,
    sort: state.sorting.length ? state.sorting.map((s) => (s.desc ? `${s.id}:desc` : s.id)) : undefined,
    lang: locale,
  };
}

/**
 * Cursor-paged list for DataTable: `fetchPage(cursor)` returns one server page. With a server
 * `view` the rows on screen stay until those of the new filter or sort arrive.
 */
export function useCursorList<T>(
  key: QueryKey,
  fetchPage: (cursor: string | undefined) => Promise<PageOf<T>>,
  { enabled = true, view }: { enabled?: boolean; view?: ServerView } = {},
) {
  type Pages = InfiniteData<PageOf<T>, string | undefined>;
  const query = useInfiniteQuery<PageOf<T>, Error, Pages, QueryKey, string | undefined>({
    queryKey: view ? [...key, view] : key,
    enabled,
    placeholderData: (previous, query) =>
      view && query && hashKey(query.queryKey.slice(0, -1)) === hashKey(key) ? previous : undefined,
    queryFn: ({ pageParam }) => fetchPage(pageParam),
    initialPageParam: undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  });
  const { hasNextPage, isFetchingNextPage, fetchNextPage } = query;
  const onLoadMore = useCallback(() => {
    if (hasNextPage && !isFetchingNextPage) void fetchNextPage();
  }, [hasNextPage, isFetchingNextPage, fetchNextPage]);
  return {
    rows: query.data?.pages.flatMap((p) => p.items) ?? [],
    loading: query.isPending,
    error: query.error,
    retry: () => void query.refetch(),
    hasMore: hasNextPage,
    loadingMore: isFetchingNextPage,
    /** The rows shown are still those of the previous filter or sort. */
    refreshing: query.isPlaceholderData,
    onLoadMore,
  };
}

/** The caller's saved views of one list (D-089) and the table state being edited. */
export function useSavedViews(listKey: string) {
  const client = useQueryClient();
  const key = ["views", listKey];
  const views = useQuery({
    queryKey: key,
    queryFn: () => call(api.GET("/api/v1/views", { params: { query: { list_key: listKey } } })),
  });
  const [state, setState] = useState<TableViewState>(emptyViewState);
  const [current, setCurrent] = useState<string | null>(null);
  const save = useMutation({
    mutationFn: (name: string) =>
      call(api.PUT("/api/v1/views", { body: { list_key: listKey, name, state: { ...state } } })),
    onSuccess: (view) => {
      setCurrent(view.id);
      void client.invalidateQueries({ queryKey: key });
    },
  });
  const remove = useMutation({
    mutationFn: (id: string) => call(api.DELETE("/api/v1/views/{view_id}", { params: { path: { view_id: id } } })),
    onSuccess: () => {
      setCurrent(null);
      void client.invalidateQueries({ queryKey: key });
    },
  });
  function apply(id: string | null) {
    setCurrent(id);
    const view = views.data?.find((v) => v.id === id);
    setState(view ? { ...emptyViewState, ...(view.state as Partial<TableViewState>) } : emptyViewState);
  }
  return { views: views.data ?? [], state, setState, current, apply, save, remove };
}
