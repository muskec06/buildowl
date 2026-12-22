import type { ExportView } from "@/design";
import type { Locale } from "@/i18n";

/**
 * Server Excel export URL for a list view (D-099): the list's server filters plus the view's
 * visible columns (in order), sort ("id" / "id:desc") and text filter.
 */
export function exportUrl(
  path: string,
  filters: Record<string, string | boolean | undefined>,
  view: ExportView,
  locale: Locale,
): string {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) if (value) query.append(key, String(value));
  for (const id of view.columns) query.append("columns", id);
  for (const s of view.sorting) query.append("sort", s.desc ? `${s.id}:desc` : s.id);
  if (view.filter) query.set("q", view.filter);
  query.set("lang", locale);
  return `${path}?${query}`;
}
