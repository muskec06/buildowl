import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useSyncExternalStore } from "react";

import { offlineQueue, type QueueEntry, type QueueEvent } from "./queue";

let snapshot: QueueEntry[] = offlineQueue.list();
offlineQueue.subscribe(() => {
  snapshot = offlineQueue.list();
});

const subscribe = (notify: () => void) => offlineQueue.subscribe(notify);

/** The current user's queued writes (re-renders when the queue changes). */
export function useQueueEntries(): QueueEntry[] {
  return useSyncExternalStore(subscribe, () => snapshot, () => snapshot);
}

/** Run `listener` for queue events (e.g. a queued photo got through). */
export function useQueueEvents(listener: (event: QueueEvent) => void): void {
  const latest = useRef(listener);
  useEffect(() => {
    latest.current = listener;
  });
  useEffect(() => offlineQueue.subscribe((event) => latest.current(event)), []);
}

function subscribeOnline(notify: () => void) {
  window.addEventListener("online", notify);
  window.addEventListener("offline", notify);
  return () => {
    window.removeEventListener("online", notify);
    window.removeEventListener("offline", notify);
  };
}

export function useOnline(): boolean {
  return useSyncExternalStore(subscribeOnline, () => navigator.onLine, () => true);
}

/** Start the queue for the signed-in user; refresh the lists a sent write touched. */
export function useOfflineQueue(userId: string): void {
  const client = useQueryClient();
  useEffect(() => {
    void offlineQueue.start(userId);
    const off = offlineQueue.subscribe((event) => {
      if (event.type !== "sent") return;
      for (const key of event.entry.invalidate ?? []) void client.invalidateQueries({ queryKey: key });
    });
    return () => {
      off();
      offlineQueue.stop();
    };
  }, [userId, client]);
}
