/** Number and date formatting without floating point: money arrives from the API as a
 * Decimal string ("141829452.00") and is formatted digit by digit (CLAUDE.md: no floats). */

import type { Locale } from "@/i18n";

const SEPARATORS: Record<Locale, { group: string; decimal: string }> = {
  tr: { group: ".", decimal: "," },
  en: { group: ",", decimal: "." },
};
export const TIME_ZONE = "Europe/Istanbul";

/** Parse "-12.345" into sign, integer digits and fraction digits (validated). */
function parts(value: string): { negative: boolean; int: string; frac: string } {
  const match = /^(-)?(\d+)(?:\.(\d+))?$/.exec(value.trim());
  if (!match) throw new Error(`not a decimal string: ${value}`);
  return { negative: Boolean(match[1]), int: match[2]!.replace(/^0+(?=\d)/, ""), frac: match[3] ?? "" };
}

/** Round a decimal string to `places` (ROUND_HALF_UP, away from zero like Python's Decimal). */
export function roundDecimal(value: string, places: number): string {
  const { negative, int, frac } = parts(value);
  const scaled = BigInt(int + frac.padEnd(places + 1, "0").slice(0, places + 1));
  const rounded = scaled / 10n + (scaled % 10n >= 5n ? 1n : 0n);
  const digits = rounded.toString().padStart(places + 1, "0");
  const head = digits.slice(0, digits.length - places) || "0";
  const tail = places > 0 ? `.${digits.slice(digits.length - places)}` : "";
  const zero = /^0+$/.test(head + tail.slice(1));
  return `${negative && !zero ? "-" : ""}${head}${tail}`;
}

/** Exact comparison of two decimal strings (-1, 0, 1); no floating point. */
export function compareDecimal(a: string, b: string): number {
  const x = parts(a);
  const y = parts(b);
  const places = Math.max(x.frac.length, y.frac.length);
  const value = (p: typeof x) => (p.negative ? -1n : 1n) * BigInt(p.int + p.frac.padEnd(places, "0"));
  const diff = value(x) - value(y);
  return diff === 0n ? 0 : diff < 0n ? -1 : 1;
}

function cents(value: string): bigint {
  const p = parts(roundDecimal(value || "0", 2));
  return (p.negative ? -1n : 1n) * BigInt(p.int + p.frac.padEnd(2, "0"));
}

/**
 * Exact money sum of decimal strings (empty = 0), each rounded half-up to 2 places first:
 * `sumMoney(["10.50", "-0.25"])` -> "10.25". For on-screen subtotals only; stored amounts
 * come from the server (calc).
 */
export function sumMoney(values: readonly string[]): string {
  const total = values.reduce((acc, v) => acc + cents(v), 0n);
  const sign = total < 0n ? "-" : "";
  const digits = (total < 0n ? -total : total).toString().padStart(3, "0");
  return `${sign}${digits.slice(0, -2)}.${digits.slice(-2)}`;
}

function group(int: string, separator: string): string {
  return int.replace(/\B(?=(\d{3})+(?!\d))/g, separator);
}

/** "141829452.5" -> "141.829.452,50" (tr) / "141,829,452.50" (en). */
export function formatDecimal(value: string, locale: Locale, places = 2): string {
  const { negative, int, frac } = parts(roundDecimal(value, places));
  const sep = SEPARATORS[locale];
  const body = group(int, sep.group) + (places > 0 ? sep.decimal + frac.padEnd(places, "0") : "");
  return negative ? `−${body}` : body;
}

export function formatMoney(value: string, locale: Locale, currency = "₺"): string {
  const text = formatDecimal(value, locale);
  return currency ? (locale === "tr" ? `${text} ${currency}` : `${currency}${text}`) : text;
}

/** Ratio string ("0.385812") as percent: "%38,58" (tr) / "38.58%" (en). */
export function formatPercent(ratio: string, locale: Locale, places = 2): string {
  const { negative, int, frac } = parts(ratio);
  const digits = (int + frac.padEnd(2, "0")).replace(/^0+(?=\d)/, "");
  const shifted = `${negative ? "-" : ""}${digits.slice(0, digits.length - Math.max(frac.length - 2, 0)) || "0"}${
    frac.length > 2 ? `.${frac.slice(2)}` : ""
  }`;
  const text = formatDecimal(shifted, locale, places);
  return locale === "tr" ? `%${text}` : `${text}%`;
}

/** Calendar date "2026-11-30" -> "30.11.2026" (no time zone shift). */
export function formatDate(isoDate: string, locale: Locale): string {
  const [y, m, d] = isoDate.slice(0, 10).split("-").map(Number);
  const date = new Date(Date.UTC(y!, m! - 1, d!));
  return new Intl.DateTimeFormat(locale === "tr" ? "tr-TR" : "en-GB", {
    timeZone: "UTC",
    day: "2-digit",
    month: locale === "tr" ? "2-digit" : "short",
    year: "numeric",
  }).format(date);
}

/** Month "2026-11" -> "Kas 2026" / "Nov 2026" (no time zone shift). */
export function formatMonth(isoMonth: string, locale: Locale): string {
  const [y, m] = isoMonth.split("-").map(Number);
  return new Intl.DateTimeFormat(locale === "tr" ? "tr-TR" : "en-GB", {
    timeZone: "UTC",
    month: "short",
    year: "numeric",
  }).format(new Date(Date.UTC(y!, m! - 1, 1)));
}

/** Today's calendar date in Europe/Istanbul as "2026-12-09". */
export function todayIso(now: Date = new Date()): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: TIME_ZONE }).format(now);
}

/** UTC timestamp -> local time in Europe/Istanbul. */
export function formatDateTime(isoTimestamp: string, locale: Locale): string {
  return new Intl.DateTimeFormat(locale === "tr" ? "tr-TR" : "en-GB", {
    timeZone: TIME_ZONE,
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(isoTimestamp));
}

/**
 * User-typed amount -> Decimal string with `places` decimals, or null when not a number.
 * tr: "1.234.567,89"; a lone dot followed by 1-2 digits ("1234.5") is read as a decimal point
 * (pasted from other systems). en: "1,234,567.89". Currency signs and spaces are ignored.
 * More decimals than `places` is invalid (never rounded silently).
 */
export function parseDecimalInput(text: string, locale: Locale, places = 2): string | null {
  let s = text.replace(/[\s₺]|TL|TRY/gi, "");
  const negative = s.startsWith("-");
  if (negative) s = s.slice(1);
  if (!s) return null;
  let int: string;
  let frac: string;
  const { group, decimal } = SEPARATORS[locale];
  if (locale === "tr" && !s.includes(decimal) && /^\d+\.\d{1,2}$/.test(s)) {
    [int, frac] = s.split(".") as [string, string];
  } else {
    const pieces = s.split(decimal);
    if (pieces.length > 2) return null;
    int = pieces[0]!;
    frac = pieces[1] ?? "";
    if (int.includes(group)) {
      if (!new RegExp(`^\\d{1,3}(\\${group}\\d{3})+$`).test(int)) return null;
      int = int.split(group).join("");
    }
  }
  if (!/^\d+$/.test(int) || !/^\d*$/.test(frac) || frac.length > places) return null;
  const head = int.replace(/^0+(?=\d)/, "");
  const tail = places > 0 ? `.${frac.padEnd(places, "0")}` : "";
  const zero = /^0+$/.test(head + frac);
  return `${negative && !zero ? "-" : ""}${head}${tail}`;
}

/** Decimal string -> editable text ("1234567.5" -> "1.234.567,50" in tr). */
export function decimalInputText(value: string, locale: Locale, places = 2): string {
  return formatDecimal(value, locale, places);
}

/** Typed date ("30.11.2026", "30/11/2026", "2026-11-30") -> ISO "2026-11-30", or null. */
export function parseDateInput(text: string): string | null {
  const s = text.trim();
  let y: number, m: number, d: number;
  const iso = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(s);
  const local = /^(\d{1,2})[./-](\d{1,2})[./-](\d{4})$/.exec(s);
  if (iso) [y, m, d] = [Number(iso[1]), Number(iso[2]), Number(iso[3])];
  else if (local) [d, m, y] = [Number(local[1]), Number(local[2]), Number(local[3])];
  else return null;
  const date = new Date(Date.UTC(y, m - 1, d));
  if (date.getUTCFullYear() !== y || date.getUTCMonth() !== m - 1 || date.getUTCDate() !== d) return null;
  return `${String(y).padStart(4, "0")}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
}

/** ISO date -> editable text: "30.11.2026" (tr) / "30/11/2026" (en). */
export function dateInputText(isoDate: string, locale: Locale): string {
  const [y, m, d] = isoDate.slice(0, 10).split("-");
  return [d, m, y].join(locale === "tr" ? "." : "/");
}

/** Move the decimal point: shiftDecimal("0.009480", 2) = "0.948", shiftDecimal("5", -2) = "0.05". */
export function shiftDecimal(value: string, places: number): string {
  const { negative, int, frac } = parts(value);
  const digits = int + frac;
  let point = int.length + places;
  let padded = digits;
  if (point <= 0) {
    padded = "0".repeat(1 - point) + digits;
    point = 1;
  } else if (point > digits.length) padded = digits.padEnd(point, "0");
  const head = padded.slice(0, point).replace(/^0+(?=\d)/, "");
  const tail = padded.slice(point).replace(/0+$/, "");
  const zero = /^0+$/.test(head + tail);
  return `${negative && !zero ? "-" : ""}${head}${tail ? `.${tail}` : ""}`;
}
