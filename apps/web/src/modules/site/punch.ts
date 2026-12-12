import { useQuery } from "@tanstack/react-query";

import { api, call, type Schemas } from "@/api/client";
import type { Tone } from "@/design";

export type Punch = Schemas["PunchOut"];
export type PunchDetail = Schemas["PunchDetailOut"];
export const PUNCH_STATUSES = ["open", "resolved", "closed"] as const;
export type PunchStatus = (typeof PUNCH_STATUSES)[number];
export const PUNCH_TONE: Record<string, Tone> = { open: "warning", resolved: "brand", closed: "success" };

export function usePunch(id: string) {
  return useQuery({
    queryKey: ["site", "punch", "item", id],
    queryFn: () => call(api.GET("/api/v1/site/punch/{item_id}", { params: { path: { item_id: id } } })),
  });
}
