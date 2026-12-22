/** Design tokens: the single source of colors, radii and shadows (PROJECT.md section 8).
 * The brand color is one token per theme; a product theme changes only `brand*`. */

export type ThemeName = "light" | "dark";

export interface Palette {
  bg: string;
  surface: string;
  surfaceMuted: string;
  border: string;
  text: string;
  textMuted: string;
  brand: string;
  brandHover: string;
  brandFg: string;
  brandSoft: string;
  success: string;
  successSoft: string;
  warning: string;
  warningSoft: string;
  danger: string;
  dangerFg: string;
  dangerSoft: string;
  focus: string;
  /** Categorical chart slots in fixed order (validated: CVD + normal-vision separation, D-097). */
  chart1: string;
  chart2: string;
}

export const palettes: Record<ThemeName, Palette> = {
  light: {
    bg: "#f5f6f8",
    surface: "#ffffff",
    surfaceMuted: "#eef0f3",
    border: "#d9dde3",
    text: "#15181c",
    textMuted: "#56606c",
    brand: "#1d5bb8",
    brandHover: "#174b99",
    brandFg: "#ffffff",
    brandSoft: "#e5eefb",
    success: "#18703f",
    successSoft: "#e3f3ea",
    warning: "#8a5700",
    warningSoft: "#fbf0d9",
    danger: "#b42c22",
    dangerFg: "#ffffff",
    dangerSoft: "#fbe7e5",
    focus: "#1d5bb8",
    chart1: "#257de0",
    chart2: "#f47230",
  },
  dark: {
    bg: "#0e1115",
    surface: "#161a20",
    surfaceMuted: "#1e232b",
    border: "#2b323c",
    text: "#e7eaee",
    textMuted: "#9ba5b2",
    brand: "#6fa3f6",
    brandHover: "#8ab5f8",
    brandFg: "#0a1020",
    brandSoft: "#1b2a44",
    success: "#4cc38a",
    successSoft: "#14302a",
    warning: "#e2b23f",
    warningSoft: "#33280f",
    danger: "#f2766c",
    dangerFg: "#1d0b0a",
    dangerSoft: "#3a1c1a",
    focus: "#8ab5f8",
    chart1: "#338ced",
    chart2: "#e76624",
  },
};

export const shape = {
  radiusSm: "4px",
  radiusMd: "6px",
  radiusLg: "10px",
  shadowCard: "0 1px 2px rgb(16 24 40 / 6%), 0 1px 3px rgb(16 24 40 / 8%)",
  shadowPop: "0 8px 24px rgb(16 24 40 / 16%)",
};

/** Text/background pairs that must reach WCAG AA (4.5:1); checked by tokens.test.ts. */
export const contrastPairs: [keyof Palette, keyof Palette][] = [
  ["text", "bg"],
  ["text", "surface"],
  ["text", "surfaceMuted"],
  ["textMuted", "surface"],
  ["textMuted", "bg"],
  ["brandFg", "brand"],
  ["brand", "surface"],
  ["success", "successSoft"],
  ["warning", "warningSoft"],
  ["danger", "dangerSoft"],
  ["dangerFg", "danger"],
  ["brand", "brandSoft"],
];

const kebab = (name: string) => name.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`);

/** CSS variables (`--bo-*`) for a theme. */
export function cssVariables(theme: ThemeName): Record<string, string> {
  const vars: Record<string, string> = {};
  for (const [key, value] of Object.entries({ ...palettes[theme], ...shape })) {
    vars[`--bo-${kebab(key)}`] = value;
  }
  return vars;
}

function luminance(hex: string): number {
  const channels = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const [r, g, b] = channels.map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r! + 0.7152 * g! + 0.0722 * b!;
}

export function contrastRatio(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi! + 0.05) / (lo! + 0.05);
}
