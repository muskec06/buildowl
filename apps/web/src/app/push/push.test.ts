import { afterEach, describe, expect, it, vi } from "vitest";

import { pushPlugin, startPush, stopPush, tapPath } from "./push";

type Callback = (payload: { value?: string; notification?: { data?: Record<string, unknown> } }) => void;

function fakeCapacitor(permission: string) {
  const listeners: Record<string, Callback> = {};
  const plugin = {
    checkPermissions: vi.fn(async () => ({ receive: "prompt" })),
    requestPermissions: vi.fn(async () => ({ receive: permission })),
    register: vi.fn(async () => {
      listeners.registration?.({ value: "fcm-token-0001" });
    }),
    addListener: vi.fn(async (event: string, cb: Callback) => {
      listeners[event] = cb;
      return { remove: vi.fn(async () => {}) };
    }),
  };
  (globalThis as { Capacitor?: unknown }).Capacitor = {
    isNativePlatform: () => true,
    getPlatform: () => "android",
    Plugins: { PushNotifications: plugin },
  };
  return { plugin, listeners };
}

function fakeFetch() {
  const fetch = vi.fn<(request: Request) => Promise<Response>>(async () => new Response(JSON.stringify({}), { status: 200 }));
  vi.stubGlobal("fetch", fetch);
  return fetch;
}

afterEach(() => {
  delete (globalThis as { Capacitor?: unknown }).Capacitor;
  localStorage.clear();
  vi.unstubAllGlobals();
});

describe("push in the mobile app", () => {
  it("does nothing in a browser", async () => {
    expect(pushPlugin()).toBeUndefined();
    const fetch = fakeFetch();
    (await startPush(vi.fn()))();
    await stopPush();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("registers the token after permission and opens the tapped screen", async () => {
    const { plugin, listeners } = fakeCapacitor("granted");
    const fetch = fakeFetch();
    const open = vi.fn();
    const stop = await startPush(open);
    expect(plugin.register).toHaveBeenCalled();
    const sent = fetch.mock.calls[0]![0];
    expect(sent.url).toMatch(/\/api\/v1\/notifications\/devices$/);
    expect(await sent.json()).toEqual({ platform: "android", token: "fcm-token-0001" });

    const tap = listeners.pushNotificationActionPerformed!;
    tap({ notification: { data: { path: "/approvals" } } });
    tap({ notification: { data: { path: "https://evil.example" } } });
    expect(open.mock.calls).toEqual([["/approvals"]]);
    stop();

    await stopPush();
    const removed = fetch.mock.calls[1]![0];
    expect(removed.url).toMatch(/\/devices\/remove$/);
    expect(await removed.json()).toEqual({ token: "fcm-token-0001" });
    expect(localStorage.getItem("buildowl.push.token")).toBeNull();
  });

  it("stays quiet when the user refuses", async () => {
    const { plugin } = fakeCapacitor("denied");
    const fetch = fakeFetch();
    await startPush(vi.fn());
    expect(plugin.register).not.toHaveBeenCalled();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("follows only paths inside the app", () => {
    expect(tapPath({ path: "/system" })).toBe("/system");
    expect(tapPath({ path: "//evil.example" })).toBeUndefined();
    expect(tapPath({ path: "javascript:alert(1)" })).toBeUndefined();
    expect(tapPath(undefined)).toBeUndefined();
  });
});
