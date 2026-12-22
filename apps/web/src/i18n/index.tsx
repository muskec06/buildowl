import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import en from "./en.json";
import tr from "./tr.json";

export type Locale = "tr" | "en";
export type MessageKey = keyof typeof tr;
export const catalogs: Record<Locale, Record<string, string>> = { tr, en };

/** Text for `key` with `{name}` placeholders filled; falls back to Turkish, then the key. */
export function translate(
  locale: Locale,
  key: string,
  params: Record<string, string | number> = {},
): string {
  const template = catalogs[locale][key] ?? catalogs.tr[key] ?? key;
  return template.replace(/\{(\w+)\}/g, (match, name: string) =>
    name in params ? String(params[name]) : match,
  );
}

interface I18n {
  locale: Locale;
  setLocale: (locale: Locale) => void;
  t: (key: MessageKey, params?: Record<string, string | number>) => string;
  /** For keys that come from data (server codes, manifest labels). */
  tx: (key: string, params?: Record<string, string | number>) => string;
}

const STORED = "buildowl.locale";
/** The language of the last signed-in user, for the screens before sign-in. */
export const rememberLocale = (locale: Locale) => localStorage.setItem(STORED, locale);
const remembered = (): Locale => (localStorage.getItem(STORED) === "en" ? "en" : "tr");

const I18nContext = createContext<I18n | null>(null);

export function I18nProvider({ children, initial }: { children: ReactNode; initial?: Locale }) {
  const [locale, setLocale] = useState<Locale>(() => initial ?? remembered());
  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);
  const t = useCallback(
    (key: string, params?: Record<string, string | number>) => translate(locale, key, params),
    [locale],
  );
  const value = useMemo(() => ({ locale, setLocale, t, tx: t as I18n["tx"] }), [locale, t]);
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18n {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n outside I18nProvider");
  return ctx;
}
