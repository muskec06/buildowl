import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";

import { api, call } from "@/api/client";

/** Parties (company cards) for pickers and labels; cached for the session. */
export function useParties() {
  const query = useQuery({
    queryKey: ["reference", "parties"],
    queryFn: () => call(api.GET("/api/v1/parties")),
    staleTime: 5 * 60_000,
  });
  const byId = useMemo(() => new Map((query.data ?? []).map((p) => [p.id, p])), [query.data]);
  return { parties: query.data ?? [], name: (id: string | null | undefined) => (id ? byId.get(id)?.name : undefined) };
}

/** Cost codes; `units` are the roots (İnşaat / Mekanik / Elektrik ...). */
export function useCostCodes() {
  const query = useQuery({
    queryKey: ["reference", "cost-codes"],
    queryFn: () => call(api.GET("/api/v1/cost-codes")),
    staleTime: 5 * 60_000,
  });
  const byId = useMemo(() => new Map((query.data ?? []).map((c) => [c.id, c])), [query.data]);
  return {
    codes: query.data ?? [],
    isPending: query.isPending,
    isError: query.isError,
    units: (query.data ?? []).filter((c) => c.parent_id === null),
    name: (id: string | null | undefined) => (id ? byId.get(id)?.name : undefined),
  };
}
