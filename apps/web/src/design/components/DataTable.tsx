import {
  flexRender,
  getCoreRowModel,
  getFilteredRowModel,
  getSortedRowModel,
  useReactTable,
  type ColumnDef,
  type FilterFn,
  type Row,
  type RowData,
  type SortingFn,
  type SortingState,
} from "@tanstack/react-table";
import { AlertTriangle, ArrowDown, ArrowUp, ChevronRight, ChevronsUpDown, Columns3, FileSpreadsheet, Rows3, Search, SlidersHorizontal } from "lucide-react";
import { useEffect, useMemo, useRef, useState, useSyncExternalStore, type KeyboardEvent, type MouseEvent, type ReactNode } from "react";
import { flushSync } from "react-dom";

import { useI18n } from "@/i18n";

import { cn } from "../cn";
import type { Density } from "../DesignProvider";
import { compareDecimal } from "../format";
import { Button, DownloadLink } from "./Button";
import { EmptyState, Skeleton } from "./Feedback";
import { Popover, Select } from "./Overlays";
import { Table, Td, Th, Tr } from "./Table";

declare module "@tanstack/react-table" {
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  interface ColumnMeta<TData extends RowData, TValue> {
    /** Header text (already translated); also used by the column chooser. */
    label: string;
    /** Right-aligned, tabular figures. */
    numeric?: boolean;
    /** Values are Decimal strings (money, rates): sort exactly, nulls (masked) last. */
    decimal?: boolean;
    /** Keep on one line (document numbers). */
    nowrap?: boolean;
    /** Heading of the card a row becomes on a phone; the first column when none is marked. */
    card?: "title";
  }
}

/** What a saved view stores (D-089): sort, quick filter, hidden columns, density, server filters. */
export interface TableViewState {
  sorting: SortingState;
  filter: string;
  hidden: string[];
  density?: Density;
  /** Server-side filters of the list (e.g. party_id, status); owned by the screen. */
  params?: Record<string, string>;
}

export const emptyViewState: TableViewState = { sorting: [], filter: "", hidden: [] };

/** Exact Decimal-string sort; masked (null) values stay last in both directions. */
function decimalSort(desc: boolean): SortingFn<unknown> {
  const last = desc ? -1 : 1; // TanStack negates the result for descending order
  return (a, b, id) => {
    const x = a.getValue<string | null>(id);
    const y = b.getValue<string | null>(id);
    if (x == null || y == null) return x == null ? (y == null ? 0 : last) : -last;
    return compareDecimal(x, y);
  };
}

function textFilter(locale: string): FilterFn<unknown> {
  return (row, id, needle: string) => {
    const value = row.getValue<unknown>(id);
    if (value == null) return false;
    return String(value).toLocaleLowerCase(locale).includes(needle.trim().toLocaleLowerCase(locale));
  };
}

export interface DataTableProps<T> {
  /** Accessible name of the table. */
  label: string;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  columns: ColumnDef<T, any>[];
  data: T[];
  getRowId: (row: T) => string;
  state: TableViewState;
  onStateChange: (state: TableViewState) => void;
  loading?: boolean;
  error?: string;
  onRetry?: () => void;
  /** The server filters and sorts: rows are shown as they come, in the order given. */
  remote?: boolean;
  /** `remote`: rows of the current filter and sort are on their way. */
  refreshing?: boolean;
  /** Cursor pagination: more pages exist on the server. */
  hasMore?: boolean;
  loadingMore?: boolean;
  onLoadMore?: () => void;
  onRowOpen?: (row: T) => void;
  empty?: { title: string; body?: string; action?: ReactNode };
  /** Extra toolbar content (saved views, actions). */
  toolbar?: ReactNode;
  /** Excel download of this view: gets the visible column ids, sort and text filter. */
  exportHref?: (view: ExportView) => string;
}

export interface ExportView {
  columns: string[];
  sorting: SortingState;
  filter: string;
}

const PHONE = "(max-width: 767px)";

/** Lists are cards below md: a table would hide its last columns (amount, status) off screen. */
function usePhone(): boolean {
  return useSyncExternalStore(
    (changed) => {
      const query = window.matchMedia?.(PHONE);
      query?.addEventListener("change", changed);
      return () => query?.removeEventListener("change", changed);
    },
    () => window.matchMedia?.(PHONE).matches ?? false,
  );
}

/** Rows drawn at first and added each time the end of the table is reached. */
const DRAW_STEP = 100;

/**
 * List pattern: quick filter, sort, column chooser, density, keyboard navigation and cursor
 * infinite scroll. Long lists are `remote`: the server filters and sorts (D-153). Otherwise both
 * run on the loaded rows, and while either is active every remaining page is loaded so the
 * result is exact (D-089).
 */
export function DataTable<T>({
  label,
  columns,
  data,
  getRowId,
  state,
  onStateChange,
  loading,
  error,
  onRetry,
  remote = false,
  refreshing,
  hasMore,
  loadingMore,
  onLoadMore,
  onRowOpen,
  empty,
  toolbar,
  exportHref,
}: DataTableProps<T>) {
  const { t, locale } = useI18n();
  const visibility = useMemo(() => Object.fromEntries(state.hidden.map((id) => [id, false])), [state.hidden]);
  const prepared = useMemo(
    () =>
      columns.map((c) => {
        if (!c.meta?.decimal || c.sortingFn) return c;
        const id = c.id ?? ("accessorKey" in c ? String(c.accessorKey) : "");
        const desc = state.sorting.find((s) => s.id === id)?.desc ?? false;
        return { ...c, sortingFn: decimalSort(desc) as SortingFn<T> };
      }),
    [columns, state.sorting],
  );
  // TanStack Table v8 is not React Compiler friendly; the component is not memoized (known).
  // eslint-disable-next-line react-hooks/incompatible-library
  const table = useReactTable<T>({
    data,
    columns: prepared,
    getRowId,
    state: { sorting: state.sorting, globalFilter: state.filter, columnVisibility: visibility },
    onSortingChange: (u) => onStateChange({ ...state, sorting: typeof u === "function" ? u(state.sorting) : u }),
    onGlobalFilterChange: (u: string) => onStateChange({ ...state, filter: u }),
    globalFilterFn: textFilter(locale) as FilterFn<T>,
    manualSorting: remote,
    manualFiltering: remote,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
  });
  const rows = table.getRowModel().rows;
  // Drawing thousands of rows freezes a phone: draw the first ones, the rest while scrolling.
  const [drawn, setDrawn] = useState(DRAW_STEP);
  const undrawn = rows.length > drawn;

  // Exact sort/filter: pull the remaining pages while either is active.
  const narrowing = !remote && (state.sorting.length > 0 || state.filter.trim() !== "");
  useEffect(() => {
    if (narrowing && hasMore && !loadingMore) onLoadMore?.();
  }, [narrowing, hasMore, loadingMore, onLoadMore]);

  // Infinite scroll: load the next page when the sentinel scrolls into view.
  const sentinel = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const node = sentinel.current;
    if (!node || !(hasMore || undrawn) || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver((entries) => {
      if (!entries.some((e) => e.isIntersecting)) return;
      if (undrawn) setDrawn((n) => n + DRAW_STEP);
      else if (!loadingMore) onLoadMore?.();
    });
    observer.observe(node);
    return () => observer.disconnect();
  }, [hasMore, undrawn, drawn, loadingMore, onLoadMore]);

  // Roving focus over rows: ↑/↓ move, Home/End jump, Enter opens.
  const [active, setActive] = useState(0);
  const body = useRef<HTMLTableSectionElement>(null);
  function focusRow(index: number) {
    const next = Math.max(0, Math.min(index, rows.length - 1));
    flushSync(() => {
      setActive(next);
      if (next >= drawn) setDrawn(next + 1);
    });
    body.current?.querySelectorAll<HTMLTableRowElement>("tr")[next]?.focus();
  }
  function onKeyDown(event: KeyboardEvent<HTMLTableSectionElement>, row: Row<T>, index: number) {
    if (event.key === "ArrowDown") focusRow(index + 1);
    else if (event.key === "ArrowUp") focusRow(index - 1);
    else if (event.key === "Home") focusRow(0);
    else if (event.key === "End") focusRow(rows.length - 1);
    else if (event.key === "Enter" && onRowOpen) onRowOpen(row.original);
    else return;
    event.preventDefault();
  }

  // One click opens the row, unless it was meant for a control in it or marked some text.
  function onRowClick(event: MouseEvent<HTMLElement>, row: Row<T>) {
    if (!onRowOpen || (event.target as HTMLElement).closest("a, button, input, select, label")) return;
    if (window.getSelection()?.toString()) return;
    onRowOpen(row.original);
  }

  const phone = usePhone();
  const [filtersOpen, setFiltersOpen] = useState(false);
  const activeFilters = Object.keys(state.params ?? {}).length + (state.sorting.length > 0 ? 1 : 0);
  const sort = state.sorting[0];
  const density = state.density;

  /** A row as a card: heading, status at the side, the other columns as labelled values. */
  function card(row: Row<T>) {
    const cells = row.getVisibleCells();
    const marked = cells.find((c) => c.column.columnDef.meta?.card === "title") ?? cells[0];
    // A record without that text goes by its document number.
    const title = marked?.getValue() ? marked : (cells.find((c) => c.column.columnDef.meta?.nowrap && c.getValue()) ?? marked);
    const status = cells.find((c) => c.column.id === "status" && c !== title);
    const draw = (c: (typeof cells)[number]) => flexRender(c.column.columnDef.cell, c.getContext());
    const heading = title && (title.getValue() ? draw(title) : "—");
    return (
      <li key={row.id} onClick={(e) => onRowClick(e, row)} className={cn("px-4 py-3", onRowOpen && "cursor-pointer active:bg-muted")}>
        <div className="flex items-start gap-2">
          <div className="min-w-0 flex-1 font-medium break-words text-fg">
            {onRowOpen ? (
              <button type="button" className="text-left" onClick={() => onRowOpen(row.original)}>
                {heading}
              </button>
            ) : (
              heading
            )}
          </div>
          {status && draw(status)}
          {onRowOpen && <ChevronRight className="mt-0.5 size-4 shrink-0 text-fg-muted" aria-hidden />}
        </div>
        <dl className="mt-1.5 grid grid-cols-2 gap-x-4 gap-y-1.5 text-sm">
          {cells
            .filter((c) => c !== title && c !== status)
            .map((c) => (
              <div key={c.id} className="min-w-0">
                <dt className="truncate text-xs text-fg-muted">{c.column.columnDef.meta?.label ?? c.column.id}</dt>
                <dd className="break-words text-fg">{c.getValue() === "" ? "—" : draw(c)}</dd>
              </div>
            ))}
        </dl>
      </li>
    );
  }
  return (
    <div className="space-y-2" data-density={density}>
      <div className="flex flex-wrap items-center gap-2">
        <label className="relative min-w-0 flex-1 md:w-64 md:flex-none">
          <span className="sr-only">{t("list.filter")}</span>
          <Search className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-fg-muted" aria-hidden />
          <input
            type="search"
            value={state.filter}
            placeholder={t("list.filter")}
            onChange={(e) => table.setGlobalFilter(e.target.value)}
            className="h-9 w-full rounded-md border border-border bg-surface pr-3 pl-8 text-sm text-fg"
          />
        </label>
        <Button
          variant="secondary"
          className="h-9 md:hidden"
          aria-expanded={filtersOpen}
          icon={<SlidersHorizontal className="size-4" aria-hidden />}
          onClick={() => setFiltersOpen(!filtersOpen)}
          aria-label={activeFilters > 0 ? `${t("list.filters")}, ${activeFilters}` : t("list.filters")}
        >
          {activeFilters > 0 && activeFilters}
        </Button>
        <div className={cn("w-full flex-wrap items-center gap-2 md:contents", filtersOpen ? "flex" : "hidden")}>
          {phone && (
            <div className="w-full">
              <Select
                aria-label={t("list.sort")}
                value={sort ? `${sort.id}:${sort.desc ? "desc" : "asc"}` : "none"}
                onValueChange={(v) => {
                  const [id = "", direction] = v.split(":");
                  onStateChange({ ...state, sorting: direction ? [{ id, desc: direction === "desc" }] : [] });
                }}
                options={[
                  { value: "none", label: t("list.sort.none") },
                  ...table
                    .getAllLeafColumns()
                    .filter((c) => c.getCanSort())
                    .flatMap((c) =>
                      (["asc", "desc"] as const).map((d) => ({
                        value: `${c.id}:${d}`,
                        label: `${c.columnDef.meta?.label ?? c.id} (${t(`list.sort.${d}`)})`,
                      })),
                    ),
                ]}
              />
            </div>
          )}
          {toolbar}
          <div className="flex items-center gap-1 md:ml-auto">
            {exportHref && (
              <DownloadLink
                variant="ghost"
                size="sm"
                icon={<FileSpreadsheet className="size-4" aria-hidden />}
                href={exportHref({
                  columns: table.getVisibleLeafColumns().map((c) => c.id),
                  sorting: state.sorting,
                  filter: state.filter.trim(),
                })}
              >
                {t("list.export")}
              </DownloadLink>
            )}
            <Popover
              trigger={
                <Button variant="ghost" size="sm" icon={<Columns3 className="size-4" aria-hidden />}>
                  {t("list.columns")}
                </Button>
              }
            >
              <fieldset className="space-y-1 p-3">
                <legend className="pb-1 text-xs font-semibold text-fg-muted uppercase">{t("list.columns")}</legend>
                {table.getAllLeafColumns().map((column) => (
                  <label key={column.id} className="flex items-center gap-2 text-sm text-fg">
                    <input
                      type="checkbox"
                      checked={column.getIsVisible()}
                      disabled={column.getIsVisible() && table.getVisibleLeafColumns().length === 1}
                      onChange={(e) =>
                        onStateChange({
                          ...state,
                          hidden: e.target.checked
                            ? state.hidden.filter((id) => id !== column.id)
                            : [...state.hidden, column.id],
                        })
                      }
                    />
                    {column.columnDef.meta?.label ?? column.id}
                  </label>
                ))}
              </fieldset>
            </Popover>
            <Button
              variant="ghost"
              size="sm"
              className="max-md:hidden"
              aria-pressed={density === "comfortable"}
              icon={<Rows3 className="size-4" aria-hidden />}
              onClick={() => onStateChange({ ...state, density: density === "comfortable" ? "compact" : "comfortable" })}
            >
              {t(density === "comfortable" ? "density.comfortable" : "density.compact")}
            </Button>
          </div>
        </div>
      </div>

      {error ? (
        <div role="alert" className="rounded-lg border border-border bg-surface">
          <EmptyState
            icon={<AlertTriangle className="size-8 text-danger" aria-hidden />}
            title={error}
            action={onRetry && <Button onClick={onRetry}>{t("list.retry")}</Button>}
          />
        </div>
      ) : phone ? (
        (loading || rows.length > 0) && (
          <ul aria-label={label} aria-busy={loading || loadingMore || refreshing || undefined} className={cn("divide-y divide-border rounded-lg border border-border bg-surface", refreshing && "opacity-60")}>
            {loading
              ? Array.from({ length: 5 }, (_, i) => (
                  <li key={i} className="space-y-2 px-4 py-3">
                    <Skeleton className="h-4 w-2/3" />
                    <Skeleton className="h-4 w-full" />
                  </li>
                ))
              : rows.slice(0, drawn).map(card)}
          </ul>
        )
      ) : (
        <Table stack={false} aria-label={label} aria-busy={loading || loadingMore || refreshing || undefined} aria-rowcount={hasMore ? -1 : rows.length} className={cn(refreshing && "opacity-60")}>
          <thead>
            {table.getHeaderGroups().map((group) => (
              <tr key={group.id}>
                {group.headers.map((header) => {
                  const meta = header.column.columnDef.meta;
                  const sorted = header.column.getIsSorted();
                  return (
                    <Th
                      key={header.id}
                      numeric={meta?.numeric}
                      aria-sort={sorted === "asc" ? "ascending" : sorted === "desc" ? "descending" : undefined}
                    >
                      {header.column.getCanSort() ? (
                        <button
                          type="button"
                          onClick={header.column.getToggleSortingHandler()}
                          className={cn("inline-flex items-center gap-1 align-middle leading-none uppercase", meta?.numeric && "flex-row-reverse")}
                        >
                          {flexRender(header.column.columnDef.header, header.getContext())}
                          {sorted === "asc" ? (
                            <ArrowUp className="size-3.5" aria-hidden />
                          ) : sorted === "desc" ? (
                            <ArrowDown className="size-3.5" aria-hidden />
                          ) : (
                            <ChevronsUpDown className="size-3.5 opacity-40" aria-hidden />
                          )}
                        </button>
                      ) : (
                        flexRender(header.column.columnDef.header, header.getContext())
                      )}
                    </Th>
                  );
                })}
                {onRowOpen && <Th aria-hidden className="w-8" />}
              </tr>
            ))}
          </thead>
          <tbody ref={body}>
            {loading
              ? Array.from({ length: 5 }, (_, i) => (
                  <Tr key={i}>
                    {table.getVisibleLeafColumns().map((c) => (
                      <Td key={c.id}>
                        <Skeleton className="h-4 w-full" />
                      </Td>
                    ))}
                  </Tr>
                ))
              : rows.slice(0, drawn).map((row, index) => (
                  <Tr
                    key={row.id}
                    tabIndex={index === active ? 0 : -1}
                    onFocus={() => setActive(index)}
                    onKeyDown={(e) => onKeyDown(e as unknown as KeyboardEvent<HTMLTableSectionElement>, row, index)}
                    onClick={(e) => onRowClick(e, row)}
                    className={cn("group outline-none focus-visible:bg-brand-soft", onRowOpen && "cursor-pointer")}
                  >
                    {row.getVisibleCells().map((cell) => (
                      <Td
                        key={cell.id}
                        numeric={cell.column.columnDef.meta?.numeric}
                        className={cn(
                          cell.column.columnDef.meta?.nowrap && "whitespace-nowrap",
                          cell.column.columnDef.meta?.card === "title" && "min-w-40",
                        )}
                      >
                        {cell.getValue() === "" ? "—" : flexRender(cell.column.columnDef.cell, cell.getContext())}
                      </Td>
                    ))}
                    {onRowOpen && (
                      <Td aria-hidden className="px-2">
                        <ChevronRight className="size-4 text-fg-muted opacity-50 group-hover:opacity-100" />
                      </Td>
                    )}
                  </Tr>
                ))}
          </tbody>
        </Table>
      )}

      {!loading && !refreshing && !error && rows.length === 0 && !hasMore && (
        <EmptyState title={state.filter ? t("list.no_match") : (empty?.title ?? t("list.empty"))} body={state.filter ? undefined : empty?.body} action={state.filter ? undefined : empty?.action} />
      )}
      {(hasMore || undrawn) && !error && (
        <div ref={sentinel} className="flex justify-center py-2">
          <Button variant="ghost" size="sm" loading={loadingMore && !undrawn} onClick={() => (undrawn ? setDrawn((n) => n + DRAW_STEP) : onLoadMore?.())}>
            {t("list.more")}
          </Button>
        </div>
      )}
    </div>
  );
}
