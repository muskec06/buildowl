import { useQuery } from "@tanstack/react-query";

import { api, call, type Schemas } from "@/api/client";

export type ProgressSummary = Schemas["ProgressSummaryOut"];
export type ProgressItem = Schemas["ProgressItemOut"];
export type ProgressLine = Schemas["ProgressOut"];

/** Leaf work items' approved state and the project's physical progress (API percent 0–100). */
export function useProgress(projectId: string | undefined) {
  return useQuery({
    queryKey: ["site", "progress", projectId],
    queryFn: () => call(api.GET("/api/v1/site/progress", { params: { query: { project_id: projectId! } } })),
    enabled: Boolean(projectId),
  });
}

/** "38.5" (percent) → "0.385" (ratio, for PercentText / Stat meter), exact on strings. */
export function percentRatio(value: string): string {
  const negative = value.trim().startsWith("-");
  const [int = "0", frac = ""] = value.trim().replace(/^[-+]/, "").split(".");
  const padded = int.padStart(3, "0");
  const head = padded.slice(0, -2).replace(/^0+(?=\d)/, "");
  return `${negative ? "-" : ""}${head}.${padded.slice(-2)}${frac}`;
}

/** A decimal typed with "," or "." → canonical "12.5"; null when not a plain decimal
 * with at most `places` fraction digits. */
export function decimalInput(text: string, places: number): string | null {
  const t = text.trim().replace(",", ".");
  const match = /^(\d+)(?:\.(\d*))?$/.exec(t);
  if (!match || (match[2] ?? "").length > places) return null;
  const int = (match[1] ?? "0").replace(/^0+(?=\d)/, "");
  const frac = (match[2] ?? "").replace(/0+$/, "");
  return frac ? `${int}.${frac}` : int;
}

/** Compare non-negative decimal strings exactly: −1, 0 or 1. */
export function compareDecimal(a: string, b: string): number {
  const [ai = "0", af = ""] = a.split(".");
  const [bi = "0", bf = ""] = b.split(".");
  const width = Math.max(ai.length, bi.length);
  const fw = Math.max(af.length, bf.length);
  const x = ai.padStart(width, "0") + af.padEnd(fw, "0");
  const y = bi.padStart(width, "0") + bf.padEnd(fw, "0");
  return x === y ? 0 : x < y ? -1 : 1;
}

/** Completion % (2 places, half up, capped at 100) of a quantity against a plan, on strings
 * via BigInt; the server recomputes it with Decimal. */
export function quantityPercent(quantity: string, planned: string): string {
  const scale = (v: string, places: number) => {
    const [i = "0", f = ""] = v.split(".");
    return BigInt(i + f.padEnd(places, "0").slice(0, places));
  };
  const q = scale(quantity, 3);
  const p = scale(planned, 3);
  if (p === 0n) return "0.00";
  // hundredths of a percent: q / p × 10000, rounded half up
  let hundredths = (q * 20000n + p) / (2n * p);
  if (hundredths > 10000n) hundredths = 10000n;
  const s = hundredths.toString().padStart(3, "0");
  return `${s.slice(0, -2)}.${s.slice(-2)}`;
}
