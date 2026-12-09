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

/** UTC timestamp -> local time in Europe/Istanbul. */
export function formatDateTime(isoTimestamp: string, locale: Locale): string {
  return new Intl.DateTimeFormat(locale === "tr" ? "tr-TR" : "en-GB", {
    timeZone: TIME_ZONE,
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(isoTimestamp));
}
