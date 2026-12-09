import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { ToastProvider } from "./components/Toast";
import { cssVariables, type ThemeName } from "./tokens";

export type Density = "compact" | "comfortable";

interface Design {
  theme: ThemeName;
  setTheme: (theme: ThemeName) => void;
  density: Density;
  setDensity: (density: Density) => void;
}

const DesignContext = createContext<Design | null>(null);

function preferredTheme(): ThemeName {
  return typeof window !== "undefined" && window.matchMedia?.("(prefers-color-scheme: dark)").matches
    ? "dark"
    : "light";
}

/** Applies the theme tokens as CSS variables and the density on <html>. */
export function DesignProvider({
  children,
  theme: initialTheme,
  density: initialDensity = "compact",
}: {
  children: ReactNode;
  theme?: ThemeName;
  density?: Density;
}) {
  const [theme, setTheme] = useState<ThemeName>(initialTheme ?? preferredTheme());
  const [density, setDensity] = useState<Density>(initialDensity);
  useEffect(() => {
    const root = document.documentElement;
    for (const [name, value] of Object.entries(cssVariables(theme))) root.style.setProperty(name, value);
    root.dataset.theme = theme;
    root.dataset.density = density;
    root.style.colorScheme = theme;
  }, [theme, density]);
  const value = useMemo(() => ({ theme, setTheme, density, setDensity }), [theme, density]);
  return (
    <DesignContext.Provider value={value}>
      <ToastProvider>{children}</ToastProvider>
    </DesignContext.Provider>
  );
}

export function useDesign(): Design {
  const ctx = useContext(DesignContext);
  if (!ctx) throw new Error("useDesign outside DesignProvider");
  return ctx;
}
