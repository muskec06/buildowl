/** Typed API client generated from the server's OpenAPI schema (`pnpm gen:api`). */
import createClient from "openapi-fetch";

import type { components, paths } from "./schema";

export type Schemas = components["schemas"];
// Absolute origin so requests also resolve outside a page context (tests, workers).
export const api = createClient<paths>({
  baseUrl: typeof window === "undefined" ? "" : window.location.origin,
  credentials: "include",
  // Resolve fetch per call so tests (and future offline queue) can swap it.
  fetch: (request) => globalThis.fetch(request),
});

/**
 * Error raised for non-2xx answers; `code` is the server's `detail.code` (i18n `error.<code>`).
 * For request validation (422 with a pydantic error list) `fields` maps each body field to the
 * pydantic error type ("missing", "greater_than", ...), for the form to show under the field.
 */
export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    public readonly fields: Record<string, string> = {},
  ) {
    super(code);
  }
}

function fieldErrors(detail: unknown): Record<string, string> {
  if (!Array.isArray(detail)) return {};
  const out: Record<string, string> = {};
  for (const item of detail as { loc?: unknown[]; type?: string }[]) {
    const loc = (item.loc ?? []).filter((p) => p !== "body");
    if (loc.length > 0) out[loc.map(String).join(".")] ??= item.type ?? "invalid";
  }
  return out;
}

/** Unwrap an openapi-fetch result: data, or an ApiError with the server code. */
export async function call<T>(
  request: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  const { data, error, response } = await request;
  if (response.ok) return data as T;
  const detail = (error as { detail?: unknown } | undefined)?.detail;
  const code =
    typeof detail === "object" && detail !== null && "code" in detail
      ? String((detail as { code: unknown }).code)
      : response.status === 422
        ? "validation"
        : "unexpected";
  throw new ApiError(response.status, code, fieldErrors(detail));
}

/** A fresh key for write requests (offline queue safe, D-077). */
export function idempotencyKey(): string {
  return crypto.randomUUID();
}
