// Single sign-on (D-128) against the local fake identity provider started by scripts/e2e.sh:
// the login screen's provider button signs the e2e user in and returns to the page asked for.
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
  await page.goto(`${base}/contract`);
  const button = page.getByRole("button", { name: "Örnek Kimlik ile giriş yap" });
  await button.waitFor();
  check(true, "login screen offers the identity provider");
  await button.click();
  await page.getByRole("heading", { name: "Sözleşmeler" }).waitFor();
  check(new URL(page.url()).pathname === "/contract", "signed in through the provider, back on the page asked for");
  const me = await (await page.request.get(`${base}/api/v1/auth/me`)).json();
  check(me.email === process.env.E2E_EMAIL, `session belongs to the provider's user (${me.email})`);

  // a forged callback is refused and lands on the login screen with a message
  await context.clearCookies();
  await page.goto(`${base}/api/v1/auth/oidc/callback?code=x&state=forged`);
  await page.getByRole("alert").waitFor();
  check((await page.getByRole("alert").textContent())?.includes("yeniden deneyin"), "forged callback refused (oidc_state)");
  check(errors.length === 0, `no page errors (${errors.join("; ")})`);
} catch (error) {
  await page?.screenshot({ path: `${process.env.TMPDIR ?? "/tmp"}/buildowl-e2e/sso-failure.png` });
  throw error;
} finally {
  await browser.close();
}
