import { useCallback, useRef, useState } from "react";
import type { z } from "zod";

import { ApiError, idempotencyKey } from "@/api/client";

/** zod issue -> i18n key. Schemas put the key in `message` (e.g. `z.string().min(1, "form.required")`). */
function issueKey(issue: z.core.$ZodIssue): string {
  if (/^[a-z_]+(\.[a-z0-9_]+)+$/.test(issue.message)) return issue.message; // an i18n key
  if (issue.code === "invalid_type") return "form.required";
  return "form.invalid";
}

/** pydantic error type (server 422) -> i18n key. */
const SERVER_TYPES: Record<string, string> = {
  missing: "form.required",
  string_too_short: "form.required",
  string_too_long: "form.too_long",
  greater_than: "form.too_small",
  greater_than_equal: "form.too_small",
  less_than: "form.too_large",
  less_than_equal: "form.too_large",
};

export interface FormOptions {
  /** Draft-only editing: when true every field is read-only and submit is refused. */
  readOnly?: boolean;
  /** Domain error codes that belong to a field, e.g. `{ duplicate_number: "number" }`. */
  codeFields?: Record<string, string>;
  /** Server field paths start with this (e.g. "changes." for a correction body); it is removed. */
  serverPrefix?: string;
}

/** Take the user to the first field with an error (long forms: it may be off the screen). */
function showFirstError() {
  setTimeout(() => document.querySelector<HTMLElement>('form [aria-invalid="true"]')?.focus(), 0);
}

/**
 * Small form state hook: values, client validation with a zod schema, server error mapping
 * (422 field list and coded domain errors) and one Idempotency-Key per logical submit,
 * kept across retries of the same values (D-077, D-091).
 */
export function useForm<S extends z.ZodObject>(schema: S, initial: z.input<S>, options: FormOptions = {}) {
  type Values = z.input<S>;
  type Key = keyof Values & string;
  const [values, setValues] = useState<Values>(initial);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const unparsable = useRef(new Set<string>());
  const key = useRef<string | null>(null);

  const set = useCallback(<K extends Key>(name: K, value: Values[K], valid = true) => {
    if (valid) unparsable.current.delete(name);
    else unparsable.current.add(name);
    key.current = null; // new values = new logical write
    setValues((v) => ({ ...v, [name]: value }));
    setErrors((e) => {
      if (!(name in e)) return e;
      const rest = { ...e };
      delete rest[name];
      return rest;
    });
  }, []);

  /** Validate; returns the parsed output or null (errors are set). */
  function validate(): z.output<S> | null {
    const found: Record<string, string> = {};
    for (const name of unparsable.current) found[name] = "form.invalid";
    const result = schema.safeParse(values);
    if (!result.success) {
      for (const issue of result.error.issues) {
        const path = issue.path.map(String).join(".");
        found[path] ??= issueKey(issue);
      }
    }
    setErrors(found);
    setFormError(null);
    if (Object.keys(found).length > 0) showFirstError();
    return Object.keys(found).length === 0 && result.success ? result.data : null;
  }

  /** Map a failed request to field errors, or to a form-level error key. */
  function applyError(error: unknown) {
    if (error instanceof ApiError) {
      const fields = Object.entries(error.fields);
      if (fields.length > 0) {
        const prefix = options.serverPrefix ?? "";
        setErrors(
          Object.fromEntries(
            fields.map(([f, type]) => [f.startsWith(prefix) ? f.slice(prefix.length) : f, SERVER_TYPES[type] ?? "form.invalid"]),
          ),
        );
        showFirstError();
        return;
      }
      const field = options.codeFields?.[error.code];
      if (field) {
        setErrors({ [field]: `error.${error.code}` });
        showFirstError();
        return;
      }
      setFormError(`error.${error.code}`);
      return;
    }
    setFormError("error.network");
  }

  /** The Idempotency-Key for the current values; reused until values change or a submit succeeds. */
  function writeKey(): string {
    key.current ??= idempotencyKey();
    return key.current;
  }

  function succeeded() {
    key.current = null;
    setFormError(null);
  }

  function reset(next: Values) {
    unparsable.current.clear();
    key.current = null;
    setValues(next);
    setErrors({});
    setFormError(null);
  }

  return {
    values,
    set,
    errors,
    formError,
    validate,
    applyError,
    writeKey,
    succeeded,
    reset,
    readOnly: options.readOnly ?? false,
  };
}

export type FormApi = ReturnType<typeof useForm>;
