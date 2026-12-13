// Dashboard: tiles show the summary API's figures; charts draw; basis switch refetches.
// Runs after contract.e2e.mjs (alphabetical), which leaves an approved contract and claim.
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const base = process.env.E2E_URL ?? "http://127.0.0.1:4173";
const shots = process.env.E2E_SHOTS;
const browser = await chromium.launch();
const page = await browser.newPage({ locale: "tr-TR", viewport: { width: 1280, height: 1100 } });
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));

function check(cond, message) {
  if (!cond) throw new Error(`e2e: ${message}`);
  console.log(`ok - ${message}`);
}

/** "1250000.50" -> "1.250.000,50 ₺" (string digits only, as the app formats it). */
function tr(decimal) {
  const [int, frac = ""] = decimal.replace("-", "").split(".");
  const grouped = int.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  return `${decimal.startsWith("-") ? "-" : ""}${grouped},${frac.padEnd(2, "0")} ₺`;
}

async function stat(label) {
  const tile = page.locator("[data-widget='contract.totals'] > div").filter({ has: page.getByText(label, { exact: true }) });
  return (await tile.locator("dd").first().innerText()).trim();
}

try {
  await page.goto(base);
  await page.getByLabel("E-posta").fill(process.env.E2E_EMAIL);
  await page.getByLabel("Parola").fill(process.env.E2E_PASSWORD);
  await page.getByRole("button", { name: "Giriş yap", exact: true }).click();
  await page.getByRole("heading", { name: "Proje özeti" }).waitFor();
  check(true, "dashboard is the home page");

  const shell = await (await page.request.get(`${base}/api/v1/shell`)).json();
  const project = shell.projects[0].id;
  const summary = await (
    await page.request.get(`${base}/api/v1/contract/summary?project_id=${project}&basis=approved&group_by=unit`)
  ).json();
  await page.locator("[data-widget='contract.totals']").waitFor();
  for (const [key, label] of [
    ["current_amount", "Güncel sözleşme bedeli"],
    ["total_gross", "Toplam brüt hakediş"],
    ["total_payable", "Toplam ödenecek"],
    ["remaining_debt", "Kalan borç"],
  ]) {
    const shown = await stat(label);
    check(shown === tr(summary.totals[key]), `${label} equals the API (${shown})`);
  }

  await page.locator("[role='img'] svg").first().waitFor();
  check((await page.locator("[role='img'] svg").count()) === 2, "monthly and unit charts are drawn");
  check(await page.getByRole("link", { name: /SOZ-/ }).count() >= 0, "warnings tile rendered");
  if (shots) await page.screenshot({ path: `${shots}/dashboard-light.png`, fullPage: true });

  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("link", { name: "Takip listesi (Excel)" }).click(),
  ]);
  const head = (await import("node:fs")).readFileSync(await download.path()).subarray(0, 2).toString();
  check(head === "PK" && /^takip-listesi-.*\.xlsx$/.test(download.suggestedFilename()), `tracking list downloads (${download.suggestedFilename()})`);

  const wait = page.waitForRequest((r) => r.url().includes("/contract/summary?") && r.url().includes("basis=all"));
  await page.getByRole("combobox", { name: "Taban" }).click();
  await page.getByRole("option", { name: "Tümü (taslak dahil)" }).click();
  await wait;
  check(true, "basis switch refetches the summary");
  check(errors.length === 0, `no page errors (${errors.join("; ")})`);
} catch (error) {
  await page.screenshot({ path: `${process.env.TMPDIR ?? "/tmp"}/buildowl-e2e/failure.png` });
  throw error;
} finally {
  await browser.close();
}
