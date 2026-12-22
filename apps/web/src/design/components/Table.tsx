import type { HTMLAttributes, TdHTMLAttributes, ThHTMLAttributes } from "react";

import { cn } from "../cn";

/** Table shell (`relative`: hidden absolute parts of inputs scroll with it, not with the page); row height follows density (`--bo-row-h`). DataTable (Faz 3/03) builds on it. */
export function Table({ className, ...rest }: HTMLAttributes<HTMLTableElement>) {
  return (
    <div className="relative overflow-x-auto rounded-lg border border-border bg-surface">
      <table className={cn("w-full border-collapse text-[length:var(--bo-text-size)]", className)} {...rest} />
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
      className={cn(
        "h-[var(--bo-row-h)] border-b border-border px-3 text-fg",
        numeric && "text-right tabular-nums",
        className,
      )}
      {...rest}
    />
  );
}

export function Tr({ className, ...rest }: HTMLAttributes<HTMLTableRowElement>) {
  return <tr className={cn("hover:bg-muted/60 last:[&>td]:border-b-0", className)} {...rest} />;
}
