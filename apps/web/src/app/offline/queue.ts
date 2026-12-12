/**
 * Offline write queue (D-119). A write that cannot reach the server (no network, 5xx) is kept on
 * the device with its Idempotency-Key and sent again in order when the connection is back; the
 * key makes a resend that already reached the server a replay, never a second record (D-077).
 * A refusal (4xx) stays in the queue as failed until the user retries or discards it.
 * Entries belong to the user who made them and are sent only in that user's session.
 */
import { ApiError } from "@/api/client";

import { browserStore, type QueueStore } from "./store";

export type FormField = { name: string; value: string } | { name: string; blob: Blob; filename: string };
export type QueuedBody = { kind: "json"; value: unknown } | { kind: "form"; fields: FormField[] };

export interface QueuedRequest {
  method: "POST" | "PATCH" | "PUT" | "DELETE";
  path: string;
  body?: QueuedBody;
  /** Idempotency-Key; the same for every attempt. */
  key: string;
  /** What the user sees in the queue list ("Fotoğraf IMG_0001.jpg"). */
  label: string;
  /** React Query key prefixes to refresh once sent. */
  invalidate?: string[][];
}

export interface QueueEntry extends QueuedRequest {
  id: string;
  owner: string;
  created_at: number;
  attempts: number;
  next_at: number;
  state: "pending" | "failed";
  /** Server error code (failed) or "network" / "server" (pending, last attempt). */
  error?: string;
}

export type SendResult = { state: "sent"; status: number; data: unknown } | { state: "queued"; id: string };
export type QueueEvent = { type: "sent"; entry: QueueEntry; status: number; data: unknown } | { type: "changed" };

const MAX_DELAY = 5 * 60_000;
export const FLUSH_EVERY = 15_000;

/** 4xx the server will answer the same way next time; 401 waits for a new login, 408/429 retry. */
function refused(status: number): boolean {
  return status >= 400 && status < 500 && ![401, 408, 425, 429].includes(status);
}

export function backoff(attempts: number): number {
  return Math.min(1000 * 2 ** attempts, MAX_DELAY);
}

async function errorCode(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: { code?: string } };
    return body.detail?.code ?? (response.status === 422 ? "validation" : "unexpected");
  } catch {
    return "unexpected";
  }
}

async function readBody(response: Response): Promise<unknown> {
  const text = await response.text();
  try {
    return text ? JSON.parse(text) : null;
  } catch {
    return null;
  }
}

export class OfflineQueue {
  private entries: QueueEntry[] = [];
  private listeners = new Set<(event: QueueEvent) => void>();
  private owner: string | null = null;
  private flushing: Promise<void> | null = null;
  private timer: ReturnType<typeof setInterval> | null = null;
  private readonly onOnline = () => void this.flush();

  constructor(
    private readonly store: QueueStore = browserStore(),
    private readonly options: {
      fetch?: (request: Request) => Promise<Response>;
      now?: () => number;
      online?: () => boolean;
      origin?: () => string;
    } = {},
  ) {}

  private get now() {
    return (this.options.now ?? Date.now)();
  }
  private online() {
    return (this.options.online ?? (() => typeof navigator === "undefined" || navigator.onLine))();
  }
  private fetch(request: Request) {
    return (this.options.fetch ?? ((r: Request) => globalThis.fetch(r)))(request);
  }

  /** Load this user's entries, send what is due, and keep trying (online event + timer). */
  async start(owner: string): Promise<void> {
    this.owner = owner;
    this.entries = await this.store.all();
    this.emit({ type: "changed" });
    if (typeof window !== "undefined") window.addEventListener("online", this.onOnline);
    this.timer ??= setInterval(() => void this.flush(), FLUSH_EVERY);
    await this.flush();
  }

  stop(): void {
    if (typeof window !== "undefined") window.removeEventListener("online", this.onOnline);
    if (this.timer) clearInterval(this.timer);
    this.timer = null;
    this.owner = null;
    this.emit({ type: "changed" });
  }

  /** The current user's entries, oldest first. */
  list(): QueueEntry[] {
    return this.entries.filter((e) => e.owner === this.owner).sort((a, b) => a.created_at - b.created_at);
  }

  subscribe(listener: (event: QueueEvent) => void): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  private emit(event: QueueEvent) {
    for (const listener of this.listeners) listener(event);
  }

  private toRequest(req: QueuedRequest): Request {
    const origin = this.options.origin?.() ?? (typeof window === "undefined" ? "http://localhost" : window.location.origin);
    const headers = new Headers({ "Idempotency-Key": req.key });
    let body: BodyInit | undefined;
    if (req.body?.kind === "json") {
      headers.set("Content-Type", "application/json");
      body = JSON.stringify(req.body.value);
    } else if (req.body?.kind === "form") {
      const form = new FormData();
      for (const f of req.body.fields) {
        if ("blob" in f) form.append(f.name, f.blob, f.filename);
        else form.append(f.name, f.value);
      }
      body = form;
    }
    return new Request(`${origin}${req.path}`, { method: req.method, headers, body, credentials: "include" });
  }

  /** One try; null when the network failed. */
  private async attempt(req: QueuedRequest): Promise<Response | null> {
    try {
      return await this.fetch(this.toRequest(req));
    } catch {
      return null;
    }
  }

  /**
   * Send now if possible. Sent → the answer; refused (4xx) → ApiError, not queued (the user is
   * there to fix it); no network or a server error → queued for later.
   */
  async send(req: QueuedRequest): Promise<SendResult> {
    let tried = false;
    if (this.online() && this.list().length === 0) {
      tried = true;
      const response = await this.attempt(req);
      if (response?.ok) return { state: "sent", status: response.status, data: await readBody(response) };
      if (response && refused(response.status)) throw new ApiError(response.status, await errorCode(response));
    }
    // Earlier writes wait in the queue: this one goes after them, in order.
    const id = await this.enqueue(req, tried ? 1 : 0);
    void this.flush();
    return { state: "queued", id };
  }

  async enqueue(req: QueuedRequest, attempts = 0): Promise<string> {
    if (!this.owner) throw new Error("offline queue not started");
    const entry: QueueEntry = {
      ...req,
      id: crypto.randomUUID(),
      owner: this.owner,
      created_at: this.now,
      attempts,
      next_at: attempts ? this.now + backoff(attempts) : this.now,
      state: "pending",
      error: attempts ? "network" : undefined,
    };
    await this.store.put(entry);
    this.entries.push(entry);
    this.emit({ type: "changed" });
    return entry.id;
  }

  /** Send due entries in order; stop at the first one that cannot get through. */
  flush(): Promise<void> {
    this.flushing ??= this.run().finally(() => (this.flushing = null));
    return this.flushing;
  }

  private async run(): Promise<void> {
    for (const entry of this.list()) {
      if (!this.online() || !this.owner) return;
      if (entry.state === "failed") continue;
      if (entry.next_at > this.now) return;
      const response = await this.attempt(entry);
      if (response?.ok) {
        await this.remove(entry.id);
        this.emit({ type: "sent", entry, status: response.status, data: await readBody(response) });
        continue;
      }
      if (response && refused(response.status)) {
        await this.update(entry, { state: "failed", error: await errorCode(response) });
        continue; // a refused write does not hold up the others
      }
      const attempts = entry.attempts + 1;
      await this.update(entry, {
        attempts,
        next_at: this.now + backoff(attempts),
        error: response ? (response.status === 401 ? "unauthenticated" : "server") : "network",
      });
      return;
    }
  }

  private async update(entry: QueueEntry, patch: Partial<QueueEntry>) {
    const next = { ...entry, ...patch };
    await this.store.put(next);
    this.entries = this.entries.map((e) => (e.id === entry.id ? next : e));
    this.emit({ type: "changed" });
  }

  private async remove(id: string) {
    await this.store.delete(id);
    this.entries = this.entries.filter((e) => e.id !== id);
    this.emit({ type: "changed" });
  }

  /** Send a failed or waiting entry again now. */
  async retry(id: string): Promise<void> {
    const entry = this.entries.find((e) => e.id === id);
    if (!entry) return;
    await this.update(entry, { state: "pending", next_at: this.now, error: undefined });
    await this.flush();
  }

  async discard(id: string): Promise<void> {
    await this.remove(id);
  }
}

/** The app's queue (one per tab). */
export const offlineQueue = new OfflineQueue();
