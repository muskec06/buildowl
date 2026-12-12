import { useQuery, useQueryClient } from "@tanstack/react-query";

import { api, call, type Schemas } from "@/api/client";
import type { GanttLink, GanttRow } from "@/design";

export type Plan = Schemas["PlanOut"];
export type Activity = Schemas["ActivityOut"];
export type Dependency = Schemas["DependencyOut"];
export type LinkKind = Dependency["kind"];
export const KINDS: LinkKind[] = ["FS", "SS", "FF"];

export function usePlan(projectId: string | undefined) {
  return useQuery({
    queryKey: ["schedule", "plan", projectId],
    queryFn: () => call(api.GET("/api/v1/schedule/plan", { params: { query: { project_id: projectId! } } })),
    enabled: Boolean(projectId),
  });
}

export function useRefreshPlan(projectId: string) {
  const client = useQueryClient();
  // The curve follows the plan: refresh both.
  return () =>
    Promise.all([
      client.invalidateQueries({ queryKey: ["schedule", "plan", projectId] }),
      client.invalidateQueries({ queryKey: ["schedule", "curve", projectId] }),
    ]);
}

/** Gantt rows in plan order; a zero-duration activity is a milestone. */
export function ganttRows(plan: Plan): GanttRow[] {
  return plan.activities.map((a) => ({
    id: a.id,
    code: a.code,
    name: a.name,
    start: a.planned_start,
    finish: a.planned_finish,
    baselineStart: a.baseline_start,
    baselineFinish: a.baseline_finish,
    actualStart: a.actual_start,
    actualFinish: a.actual_finish,
    critical: a.critical,
    milestone: a.duration === 0,
  }));
}

export function ganttLinks(plan: Plan): GanttLink[] {
  return plan.dependencies.map((d) => ({ id: d.id, from: d.predecessor_id, to: d.successor_id, kind: d.kind }));
}

/** "FS +2" / "SS −1" / "FF". */
export function linkText(kind: LinkKind, lag: number): string {
  return lag === 0 ? kind : `${kind} ${lag > 0 ? "+" : "−"}${Math.abs(lag)}`;
}
