import { CalendarDays } from "lucide-react";
import { useState, type InputHTMLAttributes } from "react";

import { useI18n } from "@/i18n";

import { cn } from "../cn";
import { dateInputText, decimalInputText, parseDateInput, parseDecimalInput } from "../format";
import { Input } from "./Field";

function trimPlaces(text: string, minPlaces: number, locale: string): string {
  const sep = locale === "tr" ? "," : ".";
  const [int, frac = ""] = text.split(sep);
  const kept = frac.replace(/0+$/, "").padEnd(minPlaces, "0");
  return kept ? `${int}${sep}${kept}` : int!;
}

type Base = Omit<InputHTMLAttributes<HTMLInputElement>, "value" | "onChange" | "type">;

/**
 * Money / decimal entry. The value is a Decimal string ("1234567.89") or "" (empty);
 * text the user types stays as typed until blur, then is shown formatted. Unparsable
 * text keeps `invalid` so the form can report it (value stays the last good one).
 */
export function MoneyInput({
  value,
  onValueChange,
  places = 2,
  minPlaces = places,
  currency = "₺",
  className,
  ...rest
}: Base & {
  value: string;
  onValueChange: (value: string, valid: boolean) => void;
  /** Most decimals accepted; `minPlaces` is the least shown (trailing zeros trimmed down to it). */
  places?: number;
  minPlaces?: number;
  currency?: string | null;
}) {
  const { locale } = useI18n();
  const [text, setText] = useState<string | null>(null); // null = not editing
  const shown = text ?? (value ? trimPlaces(decimalInputText(value, locale, places), minPlaces, locale) : "");
  return (
    <div className="relative">
      <Input
        {...rest}
        inputMode="decimal"
        autoComplete="off"
        value={shown}
        className={cn("text-right tabular-nums", currency && "pr-8", className)}
        onFocus={(e) => {
          setText(shown);
          rest.onFocus?.(e);
        }}
        onChange={(e) => {
          setText(e.target.value);
          const parsed = e.target.value.trim() === "" ? "" : parseDecimalInput(e.target.value, locale, places);
          onValueChange(parsed ?? value, parsed !== null);
        }}
        onBlur={(e) => {
          const parsed = text === null || text.trim() === "" ? "" : parseDecimalInput(text, locale, places);
          if (parsed !== null) setText(null);
          rest.onBlur?.(e);
        }}
      />
      {currency && (
        <span className="pointer-events-none absolute top-1/2 right-3 -translate-y-1/2 text-sm text-fg-muted" aria-hidden>
          {currency}
        </span>
      )}
    </div>
  );
}

/** tr-TR date entry ("gg.aa.yyyy"); the value is ISO "YYYY-MM-DD" or "". */
export function DateInput({
  value,
  onValueChange,
  className,
  ...rest
}: Base & { value: string; onValueChange: (value: string, valid: boolean) => void }) {
  const { locale, t } = useI18n();
  const [text, setText] = useState<string | null>(null);
  const shown = text ?? (value ? dateInputText(value, locale) : "");
  return (
    <div className="relative">
      <Input
        {...rest}
        inputMode="numeric"
        autoComplete="off"
        placeholder={rest.placeholder ?? t("form.date.placeholder")}
        value={shown}
        className={cn("pr-9 tabular-nums", className)}
        onFocus={(e) => {
          setText(shown);
          rest.onFocus?.(e);
        }}
        onChange={(e) => {
          setText(e.target.value);
          const parsed = e.target.value.trim() === "" ? "" : parseDateInput(e.target.value);
          onValueChange(parsed ?? value, parsed !== null);
        }}
        onBlur={(e) => {
          const parsed = text === null || text.trim() === "" ? "" : parseDateInput(text);
          if (parsed !== null) setText(null);
          rest.onBlur?.(e);
        }}
      />
      <CalendarDays className="pointer-events-none absolute top-1/2 right-3 size-4 -translate-y-1/2 text-fg-muted" aria-hidden />
    </div>
  );
}
