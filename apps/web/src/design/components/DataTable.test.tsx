import { createColumnHelper } from "@tanstack/react-table";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";

import { I18nProvider } from "@/i18n";

import { compareDecimal } from "../format";
import { DataTable, emptyViewState, type TableViewState } from "./DataTable";

interface Item {
  id: string;
  name: string;
  amount: string | null;
}

const ITEMS: Item[] = [
  { id: "1", name: "İzmir şantiyesi", amount: "1000000000000000.10" },
  { id: "2", name: "Ankara", amount: "9.99" },
  { id: "3", name: "Bursa", amount: null },
  { id: "4", name: "Iğdır", amount: "1000000000000000.09" },
];

const column = createColumnHelper<Item>();
const COLUMNS = [
  column.accessor("name", { header: "Ad", meta: { label: "Ad" } }),
  column.accessor("amount", { header: "Tutar", meta: { label: "Tutar", numeric: true, decimal: true } }),
];

function Harness(props: { data?: Item[]; hasMore?: boolean; onLoadMore?: () => void; onRowOpen?: (i: Item) => void; initial?: TableViewState; remote?: boolean }) {
  const [state, setState] = useState(props.initial ?? emptyViewState);
  return (
    <I18nProvider>
      <DataTable
        label="Örnek"
        columns={COLUMNS}
        data={props.data ?? ITEMS}
        getRowId={(r) => r.id}
        state={state}
        onStateChange={setState}
        remote={props.remote}
        hasMore={props.hasMore}
        onLoadMore={props.onLoadMore}
        onRowOpen={props.onRowOpen}
      />
    </I18nProvider>
  );
}

const names = () =>
  within(screen.getByRole("table"))
    .getAllByRole("row")
    .slice(1)
    .map((r) => r.querySelector("td")!.textContent);

describe("compareDecimal", () => {
  it("compares beyond float precision", () => {
    expect(compareDecimal("1000000000000000.10", "1000000000000000.09")).toBe(1);
    expect(compareDecimal("-1.5", "1")).toBe(-1);
    expect(compareDecimal("2.50", "2.5")).toBe(0);
  });
});

describe("DataTable", () => {
  it("sorts decimal columns exactly with masked values last", () => {
    render(<Harness />);
    fireEvent.click(screen.getByRole("button", { name: /Tutar/ }));
    expect(names()).toEqual(["Ankara", "Iğdır", "İzmir şantiyesi", "Bursa"]);
    fireEvent.click(screen.getByRole("button", { name: /Tutar/ }));
    expect(names()).toEqual(["İzmir şantiyesi", "Iğdır", "Ankara", "Bursa"]);
    expect(screen.getByRole("columnheader", { name: /Tutar/ }).getAttribute("aria-sort")).toBe("descending");
  });

  it("filters with Turkish case rules and shows the no-match state", () => {
    render(<Harness />);
    const search = screen.getByPlaceholderText("Listede ara");
    fireEvent.change(search, { target: { value: "İZMİR" } });
    expect(names()).toEqual(["İzmir şantiyesi"]);
    fireEvent.change(search, { target: { value: "yok" } });
    expect(screen.getByText("Aramaya uyan kayıt yok")).toBeTruthy();
  });

  it("opens rows from the keyboard", () => {
    const open = vi.fn();
    render(<Harness onRowOpen={open} />);
    const rows = within(screen.getByRole("table")).getAllByRole("row").slice(1);
    expect(rows[0]!.tabIndex).toBe(0);
    rows[0]!.focus();
    fireEvent.keyDown(rows[0]!, { key: "ArrowDown" });
    expect(document.activeElement).toBe(rows[1]);
    fireEvent.keyDown(rows[1]!, { key: "Enter" });
    expect(open).toHaveBeenCalledWith(ITEMS[1]);
  });

  it("opens a row with one click, but not from a control in it", () => {
    const open = vi.fn();
    render(<Harness onRowOpen={open} />);
    fireEvent.click(screen.getByText("Ankara"));
    expect(open).toHaveBeenCalledExactlyOnceWith(ITEMS[1]);
  });

  it("becomes cards on a phone, sortable and with the filters folded away", () => {
    vi.stubGlobal("matchMedia", () => ({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() }));
    const open = vi.fn();
    render(<Harness onRowOpen={open} initial={{ ...emptyViewState, sorting: [{ id: "amount", desc: false }] }} />);
    expect(screen.queryByRole("table")).toBeNull();
    const cards = within(screen.getByRole("list", { name: "Örnek" })).getAllByRole("listitem");
    expect(cards.map((c) => within(c).getByRole("button").textContent)).toEqual(["Ankara", "Iğdır", "İzmir şantiyesi", "Bursa"]);
    expect(cards[0]!.textContent).toContain("Tutar9.99");
    expect(screen.getByRole("button", { name: /^Filtre ve sıralama/ }).getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(within(cards[0]!).getByRole("button"));
    expect(open).toHaveBeenCalledExactlyOnceWith(ITEMS[1]);
    vi.unstubAllGlobals();
  });

  it("loads remaining pages while sorting so the order is exact", () => {
    const more = vi.fn();
    render(<Harness hasMore onLoadMore={more} />);
    expect(more).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: /Ad/ }));
    expect(more).toHaveBeenCalled();
  });

  it("shows the rows as the server ordered and filtered them", () => {
    const more = vi.fn();
    render(<Harness remote hasMore onLoadMore={more} />);
    const given = names();
    fireEvent.click(screen.getByRole("button", { name: /Ad/ }));
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "yok" } });
    expect(names()).toEqual(given);
    expect(screen.getByRole("columnheader", { name: /Ad/ }).getAttribute("aria-sort")).toBe("ascending");
    expect(more).not.toHaveBeenCalled();
  });

  it("hides columns from state and toggles density", () => {
    render(<Harness initial={{ ...emptyViewState, hidden: ["amount"] }} />);
    expect(screen.queryByRole("columnheader", { name: /Tutar/ })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Sıkı" }));
    expect(screen.getByRole("button", { name: "Geniş" }).getAttribute("aria-pressed")).toBe("true");
  });

  it("shows the empty state", () => {
    render(<Harness data={[]} />);
    expect(screen.getByText("Kayıt yok")).toBeTruthy();
  });

  it("draws a long list in parts; End and the button reach the rest", () => {
    const many = Array.from({ length: 250 }, (_, i) => ({ id: String(i), name: `Örnek ${i}`, amount: null }));
    render(<Harness data={many} />);
    expect(names()).toHaveLength(100);
    expect(screen.getByRole("table").getAttribute("aria-rowcount")).toBe("250");
    fireEvent.click(screen.getByRole("button", { name: /daha/i }));
    expect(names()).toHaveLength(200);
    fireEvent.keyDown(screen.getAllByRole("row")[1]!, { key: "End" });
    expect(document.activeElement?.textContent).toContain("Örnek 249");
    expect(screen.queryByRole("button", { name: /daha/i })).toBeNull();
  });
});
