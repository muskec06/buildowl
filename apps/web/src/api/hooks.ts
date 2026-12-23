import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { useEffect, useState } from "react";

import { stopPush } from "@/app/push/push";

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

/** A refused sign-in is also a 401 but says nothing about an expired session. */
export const LOGIN = ["login"];

export function useLogin() {
  const client = useQueryClient();
  return useMutation({
    mutationKey: LOGIN,
    mutationFn: (body: Schemas["LoginIn"]) => call(api.POST("/api/v1/auth/login", { body })),
    onSuccess: () => client.invalidateQueries(),
  });
}

export function useLogout() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      await stopPush().catch(() => undefined); // this phone stops getting the user's pushes
      return call(api.POST("/api/v1/auth/logout"));
    },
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

/** Today's assistant usage and whether the assistant is on (D-134); only with assistant.use. */
export function useAssistantUsage(enabled: boolean) {
  return useQuery({
    queryKey: ["assistant", "usage"],
    queryFn: () => call(api.GET("/api/v1/assistant/usage")),
    enabled,
    staleTime: 60_000,
  });
}

export type ChatAnswer = Schemas["ChatOut"];

/** One question to the assistant; the answer carries today's usage. */
export function useAssistantChat() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["ChatIn"]) => call(api.POST("/api/v1/assistant/chat", { body })),
    onSuccess: (data) => client.setQueryData(["assistant", "usage"], data.usage),
  });
}

export type ReportDraft = Schemas["ReportOut"];

/** Period report draft (D-137); nothing is saved. */
export function useAssistantReport() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["ReportIn"]) => call(api.POST("/api/v1/assistant/report", { body })),
    onSuccess: () => client.invalidateQueries({ queryKey: ["assistant", "usage"] }),
  });
}

const NO_HITS: Schemas["HitOut"][] = [];

/** Records whose number or name has `text`, asked once typing pauses (two characters or more). */
export function useRecordSearch(text: string): { hits: Schemas["HitOut"][]; searching: boolean } {
  const wanted = text.trim();
  const [q, setQ] = useState("");
  useEffect(() => {
    const timer = setTimeout(() => setQ(wanted), 250);
    return () => clearTimeout(timer);
  }, [wanted]);
  const enabled = wanted.length >= 2;
  const found = useQuery({
    queryKey: ["search", q],
    queryFn: () => call(api.GET("/api/v1/shell/search", { params: { query: { q } } })),
    enabled: enabled && q.length >= 2,
  });
  const settled = q === wanted;
  return { hits: (enabled && settled && found.data) || NO_HITS, searching: enabled && (!settled || found.isFetching) };
}
