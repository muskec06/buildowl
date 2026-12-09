import { describe, expect, it } from "vitest";

import { formatDate, formatDecimal, formatMoney, formatPercent, roundDecimal, sumMoney } from "./format";

describe("money formatting without floats", () => {
  it("groups and rounds half up", () => {
    expect(formatMoney("141829452.00", "tr")).toBe("141.829.452,00 ₺");
    expect(formatMoney("141829452.00", "en")).toBe("₺141,829,452.00");
    expect(formatDecimal("0.005", "tr")).toBe("0,01");
    expect(formatDecimal("-1234.565", "tr")).toBe("−1.234,57");
    expect(formatDecimal("12", "tr")).toBe("12,00");
    expect(formatDecimal("-0.001", "tr")).toBe("0,00");
    // beyond float precision: still exact
    expect(formatDecimal("9007199254740993.99", "en")).toBe("9,007,199,254,740,993.99");
  });

  it("rounds like Python Decimal ROUND_HALF_UP", () => {
    expect(roundDecimal("2.675", 2)).toBe("2.68");
    expect(roundDecimal("-2.675", 2)).toBe("-2.68");
    expect(roundDecimal("0.5", 0)).toBe("1");
  });

  it("formats ratios and dates", () => {
    expect(formatPercent("0.385812", "tr")).toBe("%38,58");
    expect(formatPercent("1", "en")).toBe("100.00%");
    expect(formatPercent("0.05", "tr")).toBe("%5,00");
    expect(formatDate("2026-11-30", "tr")).toBe("30.11.2026");
    expect(() => formatDecimal("1e5", "tr")).toThrow();
  });
});

describe("sumMoney", () => {
  it("adds exactly, rounding each part half-up", () => {
    expect(sumMoney(["0.10", "0.20"])).toBe("0.30");
    expect(sumMoney(["100.00", "-100.005", ""])).toBe("-0.01");
    expect(sumMoney([])).toBe("0.00");
    expect(sumMoney(["1500", "-1000.5"])).toBe("499.50");
  });
});
