import { useMemo } from "react";

import { useCostCodes } from "@/app/reference";

export type DocStatus = "draft" | "pending" | "approved" | "cancelled";
export const DOC_STATUSES: DocStatus[] = ["draft", "pending", "approved", "cancelled"];

/** VAT rates offered on expenses (ratio strings as the API takes them). */
export const VAT_RATES = ["0.20", "0.10", "0.01", "0"] as const;

/** "%20" from "0.20". */
export function vatLabel(rate: string): string {
  return `%${String(Math.round(Number(rate) * 100))}`;
}

/** Indent classes per tree depth (design spacing steps; deeper levels share the last). */
const INDENT = ["", "pl-4", "pl-8", "pl-12"] as const;
export const indent = (depth: number) => INDENT[Math.min(depth, INDENT.length - 1)];

export type TreeCode = { id: string; parent_id: string | null; code: string; name: string; depth: number };

/** Cost codes in tree order (parent before children, siblings by code) with their depth. */
export function treeOrder<T extends { id: string; parent_id: string | null; code: string }>(codes: T[]): (T & { depth: number })[] {
  const ids = new Set(codes.map((c) => c.id));
  const children = new Map<string | null, T[]>();
  for (const c of codes) {
    const parent = c.parent_id && ids.has(c.parent_id) ? c.parent_id : null;
    children.set(parent, [...(children.get(parent) ?? []), c]);
  }
  const out: (T & { depth: number })[] = [];
  const walk = (parent: string | null, depth: number) => {
    const kids = [...(children.get(parent) ?? [])].sort((a, b) => a.code.localeCompare(b.code, "tr"));
    for (const c of kids) {
      out.push({ ...c, depth });
      walk(c.id, depth + 1);
    }
  };
  walk(null, 0);
  return out;
}

/** The organization's cost codes in tree order. */
export function useCodeTree(): TreeCode[] {
  const { codes } = useCostCodes();
  return useMemo(() => treeOrder(codes), [codes]);
}
