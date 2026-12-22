import { useLayoutEffect, useRef, type HTMLAttributes, type TdHTMLAttributes, type ThHTMLAttributes } from "react";

import { cn } from "../cn";

/** Gives each cell the text of its column header: below md the header row is gone and the cell shows it. */
function labelCells(table: HTMLTableElement) {
  const heads = [...(table.tHead?.rows[0]?.cells ?? [])].map((th) => (th.querySelector(".sr-only") ? "" : (th.textContent ?? "").trim()));
  for (const body of table.tBodies)
    for (const row of body.rows) {
      let column = 0;
      let titled = false;
      for (const cell of row.cells) {
        const label = heads[column] ?? "";
        const part: "index" | "title" | "value" = label === "#" && cell.colSpan === 1 ? "index" : titled ? "value" : "title";
        titled ||= part === "title";
        column += cell.colSpan;
        if (cell.dataset.label !== label) cell.dataset.label = label;
        if (cell.dataset.part !== part) cell.dataset.part = part;
      }
    }
}

/**
 * Table shell (`relative`: hidden absolute parts of inputs scroll with it, not with the page); row
 * height follows density (`--bo-row-h`). DataTable (Faz 3/03) builds on it. Below md every row is a
 * block of labelled values (`.bo-stack` in index.css); `stack={false}` keeps a small grid as it is.
 */
export function Table({ className, stack = true, ...rest }: HTMLAttributes<HTMLTableElement> & { stack?: boolean }) {
  const table = useRef<HTMLTableElement>(null);
  // Every render: rows and headers come as children.
  useLayoutEffect(() => {
    if (stack && table.current) labelCells(table.current);
    // Wider than its place: the keyboard must be able to scroll it.
    const box = table.current?.parentElement;
    if (box && box.scrollWidth > box.clientWidth) box.tabIndex = 0;
    else box?.removeAttribute("tabindex");
  });
  return (
    <div className="relative overflow-x-auto rounded-lg border border-border bg-surface">
      <table
        ref={table}
        role="table"
        className={cn("w-full border-collapse text-[length:var(--bo-text-size)]", stack && "bo-stack", className)}
        {...rest}
      />
    </div>
  );
}

export function Th({ className, numeric, ...rest }: ThHTMLAttributes<HTMLTableCellElement> & { numeric?: boolean }) {
  return (
    <th
      scope="col"
      className={cn(
        "sticky top-0 h-[var(--bo-row-h)] border-b border-border bg-muted px-3 text-xs font-semibold tracking-wide whitespace-nowrap text-fg-muted uppercase",
        numeric ? "text-right" : "text-left",
        className,
      )}
      {...rest}
    />
  );
}

export function Td({ className, numeric, ...rest }: TdHTMLAttributes<HTMLTableCellElement> & { numeric?: boolean }) {
  return (
    <td
      role="cell"
      className={cn(
        "h-[var(--bo-row-h)] border-b border-border px-3 text-fg",
        // Cells with a field in them: air between the rows, and room to read the value.
        "has-[input:not([type=checkbox])]:min-w-32 has-[input:not([type=checkbox])]:px-1.5 has-[input:not([type=checkbox])]:py-1.5",
        "has-[[role=combobox]]:min-w-44 has-[[role=combobox]]:px-1.5 has-[[role=combobox]]:py-1.5",
        "first:has-[input:not([type=checkbox])]:min-w-56",
        numeric && "text-right tabular-nums",
        className,
      )}
      {...rest}
    />
  );
}

export function Tr({ className, ...rest }: HTMLAttributes<HTMLTableRowElement>) {
  return <tr role="row" className={cn("hover:bg-muted/60 last:[&>td]:border-b-0", className)} {...rest} />;
}
