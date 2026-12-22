// Shell smoke test: login → menu from /shell → command palette → notifications → logout.
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const base = process.env.E2E_URL ?? "http://127.0.0.1:4173";
const browser = await chromium.launch();
const page = await browser.newPage({ locale: "tr-TR" });
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));

function check(cond, message) {
  if (!cond) throw new Error(`e2e: ${message}`);
  console.log(`ok - ${message}`);
}

try {
  await page.goto(base);
  await page.getByLabel("E-posta").fill(process.env.E2E_EMAIL);
  await page.getByLabel("Parola").fill("yanlis-parola");
  await page.getByRole("button", { name: "Giriş yap", exact: true }).click();
  await page.getByRole("alert").getByText("E-posta veya parola hatalı").waitFor();
  check((await page.getByLabel("E-posta").inputValue()) === process.env.E2E_EMAIL, "a wrong password says so and keeps the e-mail");
  await page.getByLabel("Parola").fill(process.env.E2E_PASSWORD);
  await page.getByRole("button", { name: "Giriş yap", exact: true }).click();

  const nav = page.getByRole("navigation", { name: "Menü" });
  await nav.getByRole("link", { name: "Sözleşmeler" }).waitFor();
  check(await nav.getByRole("link", { name: "Sözleşmeler" }).isVisible(), "menu lists the contract module");

  await page.keyboard.press("Control+k");
  await page.getByRole("combobox").fill("sözleş");
  await page.keyboard.press("Enter");
  await page.waitForURL("**/contract");
  check(true, "command palette navigates to /contract");

  await page.waitForFunction(() => document.title === "Sözleşmeler · BuildOwl");
  check(true, "the tab is named after the screen");
  await page.goto(`${base}/olmayan-sayfa`);
  await page.getByText("Sayfa bulunamadı").waitFor();
  await page.getByRole("link", { name: "Ana sayfaya dön" }).click();
  check(true, "an unknown address says so and leads home");

  await page.getByRole("button", { name: /^Bildirimler/ }).click();
  await page.getByRole("button", { name: "Tümünü okundu yap" }).or(page.getByText("Bildirim yok")).waitFor();
  check(true, "notification popover opens");
  await page.keyboard.press("Escape");

  await page.reload();
  await nav.waitFor();
  check(true, "session survives reload");

  await page.getByRole("button", { name: "Çıkış" }).click();
  await page.getByRole("button", { name: "Giriş yap", exact: true }).waitFor();
  check(true, "logout returns to login");
  check(errors.length === 0, `no page errors (${errors.join("; ")})`);
} catch (error) {
  await page.screenshot({ path: `${process.env.TMPDIR ?? "/tmp"}/buildowl-e2e/failure.png` });
  throw error;
} finally {
  await browser.close();
}
