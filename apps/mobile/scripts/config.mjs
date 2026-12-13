// Capacitor settings from build-time environment (D-139). Plain JS so that node:test and the
// Capacitor CLI both load it without a build step.

export const DEFAULT_APP_ID = "app.buildowl.mobile";
export const SHELL_DIR = "www";

/** The company's server address: https only (http only for localhost, for development). */
export function serverUrl(raw) {
  const text = (raw ?? "").trim();
  if (!text) throw new Error("BUILDOWL_MOBILE_SERVER_URL is required (https://<company server>)");
  let url;
  try {
    url = new URL(text);
  } catch {
    throw new Error(`BUILDOWL_MOBILE_SERVER_URL is not a URL: ${text}`);
  }
  const local = ["localhost", "127.0.0.1", "10.0.2.2"].includes(url.hostname);
  if (url.protocol !== "https:" && !(local && url.protocol === "http:")) {
    throw new Error("BUILDOWL_MOBILE_SERVER_URL must use https");
  }
  if (url.pathname !== "/" || url.search || url.hash) {
    throw new Error("BUILDOWL_MOBILE_SERVER_URL must be the server root (no path)");
  }
  return url.origin;
}

export function mobileConfig(env) {
  const origin = serverUrl(env.BUILDOWL_MOBILE_SERVER_URL);
  const appId = (env.BUILDOWL_MOBILE_APP_ID ?? "").trim() || DEFAULT_APP_ID;
  if (!/^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$/.test(appId)) {
    throw new Error(`BUILDOWL_MOBILE_APP_ID is not a reverse-domain id: ${appId}`);
  }
  return {
    appId,
    appName: (env.BUILDOWL_MOBILE_APP_NAME ?? "").trim() || "BuildOwl",
    webDir: SHELL_DIR,
    server: {
      url: origin,
      cleartext: origin.startsWith("http:"), // development only (localhost)
      errorPath: "offline.html",
    },
    android: { allowMixedContent: false },
    plugins: {
      // D-140: shown while the app is open, too; the web code registers the token
      PushNotifications: { presentationOptions: ["badge", "sound", "alert"] },
    },
  };
}
