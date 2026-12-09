import { act, renderHook } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { z } from "zod";

import { ApiError } from "@/api/client";

import { useForm } from "./useForm";

const schema = z.object({ number: z.string().min(1, "form.required"), gross: z.string() });

describe("useForm", () => {
  it("validates with zod and reports unparsable inputs", () => {
    const { result } = renderHook(() => useForm(schema, { number: "", gross: "" }));
    let out: unknown;
    act(() => {
      out = result.current.validate();
    });
    expect(out).toBeNull();
    expect(result.current.errors).toEqual({ number: "form.required" });

    act(() => result.current.set("number", "S-1"));
    act(() => result.current.set("gross", "", false));
    act(() => {
      out = result.current.validate();
    });
    expect(result.current.errors).toEqual({ gross: "form.invalid" });

    act(() => result.current.set("gross", "10.00"));
    act(() => {
      out = result.current.validate();
    });
    expect(out).toEqual({ number: "S-1", gross: "10.00" });
  });

  it("maps server errors to fields or to the form", () => {
    const { result } = renderHook(() => useForm(schema, { number: "S-1", gross: "1" }, { codeFields: { duplicate_number: "number" } }));
    act(() => result.current.applyError(new ApiError(422, "validation", { gross: "greater_than" })));
    expect(result.current.errors).toEqual({ gross: "form.too_small" });
    act(() => result.current.applyError(new ApiError(409, "duplicate_number")));
    expect(result.current.errors).toEqual({ number: "error.duplicate_number" });
    act(() => result.current.applyError(new ApiError(403, "forbidden")));
    expect(result.current.formError).toBe("error.forbidden");
    act(() => result.current.applyError(new TypeError("fetch failed")));
    expect(result.current.formError).toBe("error.network");
  });

  it("reuses the idempotency key until values change or the write succeeds", () => {
    const { result } = renderHook(() => useForm(schema, { number: "S-1", gross: "1" }));
    const first = result.current.writeKey();
    expect(result.current.writeKey()).toBe(first); // retry of the same write
    act(() => result.current.set("gross", "2"));
    const second = result.current.writeKey();
    expect(second).not.toBe(first);
    act(() => result.current.succeeded());
    expect(result.current.writeKey()).not.toBe(second);
  });
});
