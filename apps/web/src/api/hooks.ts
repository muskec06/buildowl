import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ApiError, api, call, type Schemas } from "./client";

export type Me = Schemas["MeOut"];
export type Shell = Schemas["ShellOut"];

export function useMe() {
  return useQuery({
    queryKey: ["me"],
    queryFn: () => call(api.GET("/api/v1/auth/me")),
    retry: (count, error) => !(error instanceof ApiError && error.status === 401) && count < 2,
  });
}

export function useShell(enabled: boolean) {
  return useQuery({ queryKey: ["shell"], queryFn: () => call(api.GET("/api/v1/shell")), enabled });
}

export function useLogin() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["LoginIn"]) => call(api.POST("/api/v1/auth/login", { body })),
    onSuccess: () => client.invalidateQueries(),
  });
}

export function useLogout() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => call(api.POST("/api/v1/auth/logout")),
    onSettled: () => {
      // Drop cached reference answers (service worker) so the next user starts clean.
      navigator.serviceWorker?.controller?.postMessage({ type: "clear-api" });
      return client.resetQueries();
    },
  });
}

export function useUnreadCount() {
  return useQuery({
    queryKey: ["notifications", "unread"],
    queryFn: () => call(api.GET("/api/v1/notifications/unread-count")),
    refetchInterval: 60_000,
  });
}

export function useNotifications(enabled: boolean) {
  return useQuery({
    queryKey: ["notifications", "list"],
    queryFn: () => call(api.GET("/api/v1/notifications", { params: { query: { limit: 20 } } })),
    enabled,
  });
}

export function useMarkAllRead() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => call(api.POST("/api/v1/notifications/read", { body: {} })),
    onSuccess: () => client.invalidateQueries({ queryKey: ["notifications"] }),
  });
}

/** Documents waiting for the caller's approval (badge in the menu, inbox screen). */
export function usePendingApprovals() {
  return useQuery({
    queryKey: ["approvals", "pending"],
    queryFn: () => call(api.GET("/api/v1/approvals/pending")),
    refetchInterval: 60_000,
  });
}

/** Server checks for administrators (core.system.read; D-129). */
export function useSystemStatus() {
  return useQuery({
    queryKey: ["admin", "status"],
    queryFn: () => call(api.GET("/api/v1/admin/status")),
    refetchInterval: 5 * 60_000,
  });
}

/** {kind: {channel: enabled}} for the caller. */
export function useNotificationPreferences() {
  return useQuery({
    queryKey: ["notifications", "preferences"],
    queryFn: () => call(api.GET("/api/v1/notifications/preferences")),
  });
}

export function useSetNotificationPreference() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: { kind: string; channel: string; enabled: boolean }) =>
      call(api.PUT("/api/v1/notifications/preferences", { body })),
    onSuccess: (data) => client.setQueryData(["notifications", "preferences"], data),
  });
}
