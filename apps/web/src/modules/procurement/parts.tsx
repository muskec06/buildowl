import { MoneyText, formatDecimal } from "@/design";
import { useI18n } from "@/i18n";

export type DocStatus = "draft" | "pending" | "approved" | "cancelled";
export const DOC_STATUSES: DocStatus[] = ["draft", "pending", "approved", "cancelled"];

/** VAT rates offered on quotes (ratio strings as the API takes them). */
export const VAT_RATES = ["0.20", "0.10", "0.01", "0"] as const;

/** The offered rate equal to an API rate ("0.2000" -> "0.20"); any other rate as it is. */
export function vatOption(rate: string): string {
  return VAT_RATES.find((r) => Number(r) === Number(rate)) ?? rate;
}

/** Decimals actually used by a Decimal string ("2.500" -> 1, "10" -> 0). */
function usedPlaces(value: string): number {
  const frac = value.split(".")[1] ?? "";
  return frac.replace(/0+$/, "").length;
}

/** Quantity without trailing zeros: "2,5" / "10". */
export function QuantityText({ value, unit }: { value: string; unit?: string }) {
  const { locale } = useI18n();
  const text = formatDecimal(value, locale, usedPlaces(value));
  return <span className="tabular-nums">{unit ? `${text} ${unit}` : text}</span>;
}

/** Unit price: 2 to 4 decimals as entered; hidden like money without amounts permission. */
export function PriceText({ value }: { value: string | null }) {
  const { locale } = useI18n();
  if (value === null) return <MoneyText value={null} />;
  const places = Math.max(2, usedPlaces(value));
  return <span className="tabular-nums">{`${formatDecimal(value, locale, places)} ₺`}</span>;
}

/** "%20" from "0.20". */
export function vatLabel(rate: string): string {
  return `%${String(Math.round(Number(rate) * 100))}`;
}
