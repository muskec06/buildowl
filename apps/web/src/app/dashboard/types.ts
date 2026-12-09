/** What every dashboard tile receives; tiles fetch their own data (D-097). */
export type Basis = "approved" | "submitted" | "all";

export interface WidgetProps {
  projectId: string;
  basis: Basis;
  /** Calendar date the figures are computed for ("2026-12-09"). */
  today: string;
}
