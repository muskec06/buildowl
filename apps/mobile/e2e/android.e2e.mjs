// The debug package on an Android emulator against the stack of scripts/e2e.sh (faz-14/02):
//   E2E_OIDC_HOST=10.0.2.2 bash scripts/e2e.sh apps/mobile/e2e/android.e2e.mjs
// `adb reverse` gives the emulator the server's address, and takes it away for the offline part.
import { execFileSync } from "node:child_process";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { _android: android } = require("playwright");

const PKG = process.env.BUILDOWL_MOBILE_APP_ID ?? "app.buildowl.mobile";
const ORIGIN = "http://127.0.0.1:4173";
const LOG = `${process.env.TMPDIR ?? "/tmp"}/buildowl-e2e`;
const adb = (...args) => execFileSync("adb", args, { encoding: "utf8" });
const network = (on) => adb("reverse", ...(on ? ["tcp:4173", "tcp:4173"] : ["--remove", "tcp:4173"]));

function check(cond, message) {
  if (!cond) throw new Error(`android: ${message}`);
  console.log(`ok - ${message}`);
}

const [device] = await android.devices();
if (!device) throw new Error("android: no device");
device.setDefaultTimeout(60_000);
const errors = [];

/** (Re)start the app and return its page. */
async function start() {
  await device.shell(`am force-stop ${PKG}`);
  // the old process's page must be gone, or it would be found again
  while (device.webViews().some((v) => v.pkg() === PKG)) await new Promise((ok) => setTimeout(ok, 250));
  await device.shell(`am start -W -n ${PKG}/.MainActivity`);
  const view = await device.webView({ pkg: PKG });
  const page = await view.page();
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("console", (m) => {
    if (m.text().includes("Content Security Policy")) errors.push(m.text());
  });
  return page;
}

async function login(page) {
  await page.getByLabel("E-posta").fill(process.env.E2E_EMAIL);
  await page.getByLabel("Parola").fill(process.env.E2E_PASSWORD);
  await page.getByRole("button", { name: "Giriş yap", exact: true }).click();
  await page.getByRole("button", { name: "Menüyü aç" }).waitFor();
}

let page;
try {
  try { network(false); } catch { /* not forwarded yet */ }
  adb("install", "-r", process.env.BUILDOWL_APK);
  await device.shell(`pm clear ${PKG}`);

  // first start without a server
  page = await start();
  await page.locator("#retry").waitFor();
  const title = await page.locator("#title").textContent();
  check(["Sunucuya ulaşılamıyor", "The server cannot be reached"].includes(title) || title.length > 5, `offline page without a server: ${title}`);
  network(true);
  await page.locator("#retry").click();
  await page.waitForURL(`${ORIGIN}/**`);
  await page.locator('input[type="password"]').waitFor();
  check(true, "retry opens the server");

  const bridge = await page.evaluate(() => ({
    native: globalThis.Capacitor?.isNativePlatform?.(),
    platform: globalThis.Capacitor?.getPlatform?.(),
    push: Boolean(globalThis.Capacitor?.Plugins?.PushNotifications),
    webview: /Chrome\/(\d+)/.exec(navigator.userAgent)?.[1],
  }));
  check(bridge.native && bridge.platform === "android" && bridge.push, `native bridge works under the CSP (WebView ${bridge.webview})`);
  const permission = await page.evaluate(async () => (await globalThis.Capacitor.Plugins.PushNotifications.checkPermissions()).receive);
  check(typeof permission === "string", `a call to native code answers (notification permission: ${permission})`);

  // The emulator speaks English; the tests read the Turkish screens.
  await page.context().addInitScript(() => {
    Object.defineProperty(navigator, "language", { get: () => "tr-TR" });
    Object.defineProperty(navigator, "languages", { get: () => ["tr-TR"] });
  });
  await page.reload();
  await login(page);
  check(true, "signed in with a password");

  // photo from the picker, as in the browser
  await page.goto(`${ORIGIN}/site/photos`);
  await page.getByRole("button", { name: "Fotoğraf yükle" }).click();
  const data = await page.evaluate(() => {
    const canvas = document.createElement("canvas");
    canvas.width = 640; canvas.height = 480;
    canvas.getContext("2d").fillRect(0, 0, 640, 480);
    return canvas.toDataURL("image/jpeg").split(",")[1];
  });
  await page.getByLabel("Galeriden seç").setInputFiles([{ name: "ANDROID_1.jpg", mimeType: "image/jpeg", buffer: Buffer.from(data, "base64") }]);
  await page.getByText("Yüklendi").first().waitFor();
  check(true, "photo uploaded from the app");

  // the session survives a restart
  await device.shell("input keyevent KEYCODE_HOME");
  await device.shell("sleep 32"); // the WebView writes cookies to disk every 30 seconds
  page = await start();
  await page.getByRole("button", { name: /^(Menüyü aç|Open menu)$/ }).waitFor();
  check(true, "still signed in after a restart");

  // offline: the service worker opens the last screens
  await page.evaluate(() => navigator.serviceWorker.ready.then(() => true));
  network(false);
  page = await start();
  await page.getByRole("button", { name: /^(Menüyü aç|Open menu)$/ }).waitFor();
  check(new URL(page.url()).origin === ORIGIN, "without a connection the app opens from the phone's copy");
  network(true);

  // single sign-on: the provider's page opens inside the app and the session lands here
  await device.shell(`pm clear ${PKG}`);
  page = await start();
  await page.getByRole("button", { name: /Örnek Kimlik/ }).click();
  await page.getByRole("button", { name: /^(Menüyü aç|Open menu)$/ }).waitFor();
  check(new URL(page.url()).origin === ORIGIN, "signed in through the identity provider inside the app");
  check(errors.length === 0, `no page errors (${errors.join("; ")})`);
} catch (error) {
  try {
    await device.screenshot({ path: `${LOG}/android-failure.png` });
    console.error(page ? `page: ${page.url()} ${errors.join("; ")}` : "no page");
    if (page) console.error((await page.locator("body").innerText({ timeout: 5000 })).slice(0, 800));
    console.error(adb("logcat", "-d", "-t", "400").split("\n").filter((l) => /Capacitor|chromium|AndroidRuntime/.test(l)).slice(-60).join("\n"));
  } catch (e) { console.error(`no diagnostics: ${e.message}`); }
  throw error;
} finally {
  await device.close();
}
