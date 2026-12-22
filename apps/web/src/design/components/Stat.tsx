import type { ReactNode } from "react";

import { cn } from "../cn";

/** Clamp a ratio string to [0, 1] for a bar width (display only; the text shows the exact value). */
function meterWidth(ratio: string): string {
  const n = Number(ratio);
  if (!Number.isFinite(n)) return "0%";
  return `${Math.min(Math.max(n, 0), 1) * 100}%`;
}

/** Figures side by side, as many per row as fit without cutting an amount. */
export function StatGrid({ children }: { children: ReactNode }) {
  return (
    <dl className="grid grid-cols-[repeat(auto-fit,minmax(min(100%,9.5rem),1fr))] gap-3 sm:grid-cols-[repeat(auto-fit,minmax(11rem,1fr))]">
      {children}
    </dl>
  );
}

/** A headline number: label above, value below; optional meter for a 0–1 ratio. */
export function Stat({
  label,
  value,
  meter,
  tone,
  className,
}: {
  label: string;
  value: ReactNode;
  /** Ratio as a Decimal string ("0.4523"); drawn as a bar under the value. */
  meter?: string;
  tone?: "warning";
  className?: string;
}) {
  return (
    <div className={cn("@container min-w-0 rounded-md bg-muted px-3 py-2.5", className)}>
      <dt className="truncate text-xs text-fg-muted">{label}</dt>
      <dd className={cn("mt-1 text-sm font-semibold tabular-nums @[10.5rem]:text-base @[13rem]:text-lg", tone === "warning" ? "text-warning" : "text-fg")}>
        {value}
      </dd>
      {meter !== undefined && (
        <dd aria-hidden className="mt-2 h-1.5 overflow-hidden rounded-full bg-border">
          <div className="h-full rounded-full bg-brand" style={{ width: meterWidth(meter) }} />
        </dd>
      )}
    </div>
  );
}
