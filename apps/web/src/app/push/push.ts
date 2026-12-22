/**
 * Phone notifications in the mobile app (D-140). The app loads this web code from the company
 * server (D-139); Capacitor injects `window.Capacitor` and its plugins there, so no npm package
 * is needed here. In a browser everything below is a no-op.
 */
import { api } from "@/api/client";

type Listener = { remove: () => Promise<void> };
type PushPlugin = {
  checkPermissions: () => Promise<{ receive: string }>;
  requestPermissions: () => Promise<{ receive: string }>;
  register: () => Promise<void>;
  addListener: (
    event: "registration" | "pushNotificationActionPerformed",
    callback: (payload: { value?: string; notification?: { data?: Record<string, unknown> } }) => void,
  ) => Promise<Listener>;
};
type CapacitorGlobal = {
  isNativePlatform?: () => boolean;
  getPlatform?: () => string;
  Plugins?: { PushNotifications?: PushPlugin };
};

const TOKEN_KEY = "buildowl.push.token";

function capacitor(): CapacitorGlobal | undefined {
  return (globalThis as { Capacitor?: CapacitorGlobal }).Capacitor;
}

/** Inside the native app there is no print dialog (window.print does nothing). */
export function isNativeApp(): boolean {
  return capacitor()?.isNativePlatform?.() ?? false;
}

/** The push plugin when running inside the native app, else undefined. */
export function pushPlugin(): { plugin: PushPlugin; platform: string } | undefined {
  const cap = capacitor();
  const plugin = cap?.Plugins?.PushNotifications;
  if (!cap?.isNativePlatform?.() || !plugin) return undefined;
  return { plugin, platform: cap.getPlatform?.() ?? "android" };
}

/** Only a path inside the app (from our own server's push data) is followed. */
export function tapPath(data: Record<string, unknown> | undefined): string | undefined {
  const path = data?.path;
  return typeof path === "string" && /^\/(?!\/)[\w\-/]*$/.test(path) ? path : undefined;
}

/**
 * Ask for permission, register and send the token to the server; a tap on a notification
 * opens its screen. Returns a cleanup function.
 */
export async function startPush(open: (path: string) => void): Promise<() => void> {
  const found = pushPlugin();
  if (!found) return () => {};
  const { plugin, platform } = found;
  let permission = (await plugin.checkPermissions()).receive;
  if (permission === "prompt" || permission === "prompt-with-rationale") {
    permission = (await plugin.requestPermissions()).receive;
  }
  if (permission !== "granted") return () => {};
  const listeners = await Promise.all([
    plugin.addListener("registration", ({ value }) => {
      if (!value) return;
      localStorage.setItem(TOKEN_KEY, value);
      void api.POST("/api/v1/notifications/devices", { body: { platform, token: value } });
    }),
    plugin.addListener("pushNotificationActionPerformed", ({ notification }) => {
      const path = tapPath(notification?.data);
      if (path) open(path);
    }),
  ]);
  await plugin.register();
  return () => listeners.forEach((l) => void l.remove());
}

/** Forget this phone's token on the server (before logout). */
export async function stopPush(): Promise<void> {
  const token = localStorage.getItem(TOKEN_KEY);
  if (!token || !pushPlugin()) return;
  localStorage.removeItem(TOKEN_KEY);
  await api.POST("/api/v1/notifications/devices/remove", { body: { token } });
}
