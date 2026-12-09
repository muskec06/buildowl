import { describe, expect, it } from "vitest";

import { catalogs, translate } from ".";

describe("i18n", () => {
  it("tr and en have the same keys", () => {
    expect(Object.keys(catalogs.en).sort()).toEqual(Object.keys(catalogs.tr).sort());
  });

  it("translates with fallback", () => {
    expect(translate("en", "status.pending")).toBe("Pending");
    expect(translate("tr", "missing.key")).toBe("missing.key");
    expect(translate("tr", "x {a}", { a: 1 })).toBe("x 1"); // unknown key: the key itself, filled
  });
});
