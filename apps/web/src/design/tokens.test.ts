import { describe, expect, it } from "vitest";

import { contrastPairs, contrastRatio, cssVariables, palettes, type ThemeName } from "./tokens";

describe("design tokens", () => {
  for (const theme of ["light", "dark"] as ThemeName[]) {
    it(`${theme}: text pairs meet WCAG AA (4.5:1)`, () => {
      const failing = contrastPairs
        .map(([fg, bg]) => [fg, bg, contrastRatio(palettes[theme][fg], palettes[theme][bg])] as const)
        .filter(([, , ratio]) => ratio < 4.5);
      expect(failing).toEqual([]);
    });
  }

  it("both themes define the same tokens", () => {
    expect(Object.keys(cssVariables("dark"))).toEqual(Object.keys(cssVariables("light")));
    expect(cssVariables("light")["--bo-surface-muted"]).toBe(palettes.light.surfaceMuted);
  });
});
