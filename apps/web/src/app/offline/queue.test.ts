import { describe, expect, it } from "vitest";

import { ApiError } from "@/api/client";

import { OfflineQueue, backoff, type QueuedRequest } from "./queue";
import { MemoryStore } from "./store";

type Reply = number | "network";

function setup(replies: Reply[] = []) {
  const state = { online: true, now: 1_000, replies: [...replies] };
  const sent: { key: string | null; method: string; url: string; form?: FormData; json?: unknown }[] = [];
  const store = new MemoryStore();
  const queue = new OfflineQueue(store, {
    online: () => state.online,
    now: () => state.now,
    origin: () => "https://test",
    fetch: async (request) => {
      const reply = state.replies.shift() ?? 201;
      if (reply === "network") throw new TypeError("Failed to fetch");
      const type = request.headers.get("Content-Type") ?? "";
      sent.push({
        key: request.headers.get("Idempotency-Key"), method: request.method, url: request.url,
        form: type.startsWith("multipart/") ? await request.formData() : undefined,
        json: type.startsWith("application/json") ? await request.json() : undefined,
      });
      const body = reply >= 400 ? { detail: { code: "invalid_reference" } } : { id: `r${sent.length}` };
      return new Response(JSON.stringify(body), { status: reply, headers: { "Content-Type": "application/json" } });
    },
  });
  return { state, sent, store, queue };
}

const photo = (n: number): QueuedRequest => ({
  method: "POST",
  path: "/api/v1/site/photos",
  key: `key-${n}`,
  label: `IMG_${n}.jpg`,
  body: { kind: "form", fields: [{ name: "file", blob: new Blob([`img${n}`], { type: "image/jpeg" }), filename: `IMG_${n}.jpg` }, { name: "project_id", value: "p1" }] },
});

describe("offline queue", () => {
  it("sends at once when online and returns the answer", async () => {
    const { queue, sent } = setup([201]);
    await queue.start("u1");
    const result = await queue.send(photo(1));
    expect(result).toEqual({ state: "sent", status: 201, data: { id: "r1" } });
    expect(sent[0]!.key).toBe("key-1");
    expect(sent[0]!.form!.get("project_id")).toBe("p1");
    expect(queue.list()).toEqual([]);
    queue.stop();
  });

  it("keeps writes made offline and sends them once, in order, with the same key", async () => {
    const { queue, sent, state, store } = setup();
    await queue.start("u1");
    state.online = false;
    const first = await queue.send(photo(1));
    await queue.send({ method: "PATCH", path: "/api/v1/site/photos/x", key: "key-2", label: "edit", body: { kind: "json", value: { tags: ["a"] } } });
    expect(first.state).toBe("queued");
    expect(sent).toHaveLength(0);
    expect((await store.all()).map((e) => e.label)).toEqual(["IMG_1.jpg", "edit"]);

    const events: string[] = [];
    queue.subscribe((e) => e.type === "sent" && events.push(e.entry.key));
    state.online = true;
    await queue.flush();
    expect(sent.map((s) => [s.method, s.key])).toEqual([["POST", "key-1"], ["PATCH", "key-2"]]);
    expect(sent[1]!.json).toEqual({ tags: ["a"] });
    expect(events).toEqual(["key-1", "key-2"]);
    expect(await store.all()).toEqual([]);
    await queue.flush();
    expect(sent).toHaveLength(2); // nothing sent twice
    queue.stop();
  });

  it("backs off on network and server errors, keeping order", async () => {
    const { queue, sent, state } = setup(["network", 503, 201, 201]);
    await queue.start("u1");
    const result = await queue.send(photo(1)); // network → queued, first retry later
    expect(result.state).toBe("queued");
    await queue.send(photo(2)); // queued behind it
    expect(queue.list().map((e) => [e.attempts, e.error])).toEqual([[1, "network"], [0, undefined]]);
    await queue.flush();
    expect(sent).toHaveLength(0); // not due yet
    state.now += backoff(1);
    await queue.flush(); // 503
    expect(queue.list()[0]).toMatchObject({ attempts: 2, error: "server", next_at: state.now + backoff(2) });
    expect(sent).toHaveLength(1);
    state.now += backoff(2);
    await queue.flush();
    expect(sent.map((s) => s.key)).toEqual(["key-1", "key-1", "key-2"]);
    expect(queue.list()).toEqual([]);
    expect(backoff(20)).toBe(5 * 60_000);
    queue.stop();
  });

  it("keeps a refused write as failed without holding up the rest; retry and discard", async () => {
    const { queue, sent, state } = setup([409, 201, 201]);
    await queue.start("u1");
    state.online = false;
    await queue.send(photo(1));
    await queue.send(photo(2));
    state.online = true;
    await queue.flush();
    expect(queue.list().map((e) => [e.key, e.state, e.error])).toEqual([["key-1", "failed", "invalid_reference"]]);
    expect(sent.map((s) => s.key)).toEqual(["key-1", "key-2"]);
    await queue.retry(queue.list()[0]!.id);
    expect(queue.list()).toEqual([]);
    state.online = false;
    await queue.send(photo(3));
    await queue.discard(queue.list()[0]!.id);
    expect(queue.list()).toEqual([]);
    queue.stop();
  });

  it("throws a refusal while online instead of queueing", async () => {
    const { queue } = setup([422]);
    await queue.start("u1");
    await expect(queue.send(photo(1))).rejects.toMatchObject({ status: 422, code: "invalid_reference" });
    await expect(queue.send(photo(1))).resolves.toMatchObject({ state: "sent" });
    expect(ApiError).toBeTruthy();
    queue.stop();
  });

  it("waits after 401 and sends only the signed-in user's entries", async () => {
    const { queue, sent, state, store } = setup([401]);
    await queue.start("u1");
    state.online = false;
    await queue.send(photo(1));
    queue.stop();
    await queue.start("u2"); // another user signs in on this device
    expect(queue.list()).toEqual([]);
    state.online = true;
    await queue.flush();
    expect(sent).toHaveLength(0);
    queue.stop();
    await queue.start("u1"); // 401: session gone, stays pending
    expect(queue.list()[0]).toMatchObject({ state: "pending", error: "unauthenticated" });
    expect(await store.all()).toHaveLength(1);
    queue.stop();
  });
});
