import { describe, expect, it } from "vitest";

import { dateInputText, parseDateInput, parseDecimalInput } from "./format";

describe("parseDecimalInput", () => {
  it.each([
    ["1.234.567,89", "1234567.89"],
    ["1234567,8", "1234567.80"],
    ["1234.5", "1234.50"],
    ["1.234", "1234.00"],
    ["  12 ₺ ", "12.00"],
    ["-0,00", "0.00"],
    ["-15,5", "-15.50"],
    ["0001,10", "1.10"],
  ])("tr %s -> %s", (text, out) => expect(parseDecimalInput(text, "tr")).toBe(out));

  it.each(["", "abc", "1,2,3", "12,345", "1.23.4", "1,234,5", "--1"])("tr rejects %j", (text) =>
    expect(parseDecimalInput(text, "tr")).toBeNull(),
  );

  it("reads en separators", () => {
    expect(parseDecimalInput("1,234,567.89", "en")).toBe("1234567.89");
    expect(parseDecimalInput("1.234,56", "en")).toBeNull();
  });

  it("keeps big amounts exact", () => {
    expect(parseDecimalInput("9.007.199.254.740.993,01", "tr")).toBe("9007199254740993.01");
  });
});

describe("parseDateInput", () => {
  it("accepts local and ISO forms and rejects impossible dates", () => {
    expect(parseDateInput("30.11.2026")).toBe("2026-11-30");
    expect(parseDateInput("1/2/2027")).toBe("2027-02-01");
    expect(parseDateInput("2026-11-30")).toBe("2026-11-30");
    expect(parseDateInput("29.02.2027")).toBeNull();
    expect(parseDateInput("29.02.2028")).toBe("2028-02-29");
    expect(parseDateInput("31.4.2026")).toBeNull();
    expect(parseDateInput("2026")).toBeNull();
  });

  it("formats for editing", () => {
    expect(dateInputText("2026-11-30", "tr")).toBe("30.11.2026");
    expect(dateInputText("2026-11-30", "en")).toBe("30/11/2026");
  });
});
