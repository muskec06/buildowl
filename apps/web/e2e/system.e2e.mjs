// Administrator "Sistem durumu" page (D-129) and notification preferences (D-130).
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const base = process.env.E2E_URL ?? "http://127.0.0.1:4173";
const browser = await chromium.launch();
const errors = [];

function check(cond, message) {
  if (!cond) throw new Error(`e2e: ${message}`);
  console.log(`ok - ${message}`);
}

let page;
try {
  const context = await browser.newContext({ locale: "tr-TR" });
  page = await context.newPage();
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(`${base}/`);
  await page.getByLabel("E-posta").fill(process.env.E2E_EMAIL);
  await page.getByLabel("Parola").fill(process.env.E2E_PASSWORD);
  await page.getByRole("button", { name: "Giriş yap", exact: true }).click();

  const nav = page.getByRole("navigation", { name: "Menü" });
  await nav.getByRole("link", { name: "Sistem durumu" }).click();
  await page.getByRole("heading", { name: "Sistem durumu" }).waitFor();
  check(true, "administrator reaches the system status page from the menu");
  await page.getByRole("heading", { name: "Bulgular" }).waitFor();
  const details = page.getByRole("table");
  await details.getByText("Veritabanı", { exact: true }).waitFor();
  check((await details.textContent())?.includes("Çalışıyor"), "database and file store shown as running");
  check(await page.getByText("Sürüm").isVisible(), "version shown");

  // notification preferences: reached from the bell, a switch is saved on the server
  await page.getByRole("button", { name: /^Bildirimler/ }).click();
  await page.getByRole("link", { name: "Bildirim tercihleri" }).click();
  await page.getByRole("heading", { name: "Bildirim tercihleri" }).waitFor();
  const box = page.getByRole("checkbox", { name: "Belgem onaylandı — Uygulama içi" });
  check(await box.isChecked(), "in-app notice for approved documents is on by default");
  await Promise.all([
    page.waitForResponse((r) => r.url().endsWith("/api/v1/notifications/preferences") && r.request().method() === "PUT"),
    box.uncheck(),
  ]);
  const prefs = await (await page.request.get(`${base}/api/v1/notifications/preferences`)).json();
  check(prefs["document.approved"].in_app === false, "preference saved on the server");
  await box.check();
  check(errors.length === 0, `no page errors (${errors.join("; ")})`);
} catch (error) {
  await page?.screenshot({ path: `${process.env.TMPDIR ?? "/tmp"}/buildowl-e2e/system-failure.png` });
  throw error;
} finally {
  await browser.close();
}
