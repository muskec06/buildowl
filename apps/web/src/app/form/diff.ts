import { shiftDecimal } from "@/design";

type Body = Record<string, string | null>;

/** Fields of `after` that differ from `before`; decimals compare by value ("12.50" = "12.5"). */
export function changedFields(before: Body, after: Body): Body {
  const norm = (x: string | null | undefined) =>
    x != null && /^-?\d+(\.\d+)?$/.test(x) ? shiftDecimal(x, 0) : (x ?? null);
  return Object.fromEntries(Object.entries(after).filter(([k, v]) => norm(v) !== norm(before[k])));
}
