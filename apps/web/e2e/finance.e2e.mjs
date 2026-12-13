// Finance flow: payment → allocate to the approved claim → submit → approve (another user) →
// contract detail shows the payment and its summary counts it; then a received cheque is
// recorded and marked paid. Runs after contract.e2e.mjs (alphabetical): contract E2E-1 with an
// approved claim for 30.11.2026 exists.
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

async function login(email, path) {
  const context = await browser.newContext({ locale: "tr-TR", viewport: { width: 1280, height: 1000 } });
  const page = await context.newPage();
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(`${base}${path}`);
  await page.getByLabel("E-posta").fill(email);
  await page.getByLabel("Parola").fill(process.env.E2E_PASSWORD);
  await page.getByRole("button", { name: "Giriş yap", exact: true }).click();
  return page;
}

async function figure(page, label) {
  const box = page.locator("dl > div").filter({ has: page.getByText(label, { exact: true }) });
  return (await box.locator("dd").first().innerText()).trim();
}

async function pick(page, label, option) {
  await page.getByLabel(label, { exact: true }).click();
  await page.getByRole("option", { name: option }).click();
}

let page;
try {
  page = await login(process.env.E2E_EMAIL, "/finance");
  await page.getByRole("heading", { name: "Ödemeler" }).waitFor();
  await page.getByRole("button", { name: "Yeni ödeme" }).click();
  await pick(page, "Firma", "Örnek Taşeron E2E");
  await page.getByLabel("Ödeme tarihi").fill("05.12.2026");
  await page.getByLabel(/^Tutar/).fill("100.000");
  const claimRow = page.getByLabel(/^Bu ödemeden — Sözleşme E2E-1 — Hakediş 30\.11\.2026/);
  await claimRow.fill("150.000");
  await claimRow.blur();
  await page.getByText("Dağıtım ödeme tutarını aşıyor").waitFor();
  check(await page.getByRole("button", { name: "Kaydet" }).isDisabled(), "over-allocation blocks saving");
  await claimRow.fill("100.000");
  await claimRow.blur();
  await page.getByRole("button", { name: "Kaydet" }).click();
  await page.getByText("Ödeme — Örnek Taşeron E2E — 05.12.2026").waitFor();
  check(await page.getByRole("cell", { name: /Sözleşme E2E-1 — Hakediş 30\.11\.2026/ }).isVisible(), "payment saved with its allocation");

  const submitted = page.waitForResponse((r) => r.url().endsWith("/submit") && r.request().method() === "POST");
  await page.getByRole("toolbar").getByRole("button", { name: "Onaya gönder" }).click();
  check((await submitted).ok(), "payment submitted");
  await page.getByRole("heading", { level: 1 }).getByText("Onayda").waitFor();
  const url = page.url();
  await page.context().close();

  page = await login(process.env.E2E_APPROVER, url.slice(base.length));
  await page.getByRole("toolbar").getByRole("button", { name: "Onayla" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Onayla" }).click();
  await page.getByRole("heading", { level: 1 }).getByText("Onaylı").waitFor();
  const number = await page.getByRole("heading", { level: 1 }).textContent();
  check(/ODM-\d{4}-\d{4}/.test(number ?? ""), `payment approved by another user (${number})`);

  await page.goto(`${base}/contract`);
  await page.getByRole("cell", { name: "E2E-1" }).dblclick();
  const payments = page.getByRole("table", { name: "Ödemeler" });
  await payments.getByRole("cell", { name: "Onaylı" }).waitFor();
  check(await payments.getByText("100.000,00 ₺").isVisible(), "contract detail lists the approved payment");
  check((await figure(page, "Hakediş ödemeleri")) === "100.000,00 ₺", "contract summary counts the payment");

  // --- cheque: received, overdue, then paid ---
  await page.getByRole("link", { name: "Çekler" }).click();
  await page.getByRole("heading", { name: "Çekler" }).waitFor();
  await page.getByRole("button", { name: "Yeni çek" }).click();
  await pick(page, "Yön", "Alınan");
  await pick(page, "Firma", "Örnek Taşeron E2E");
  await page.getByLabel("Banka").fill("Örnek Bankası");
  await page.getByLabel("Çek no").fill("E2E-001");
  await page.getByLabel("Keşideci").fill("Örnek Keşideci");
  await page.getByLabel("Vade").fill("15.01.2026");
  await page.getByLabel("Tutar", { exact: true }).fill("25.000");
  await page.getByRole("button", { name: "Kaydet" }).click();
  await page.getByText("Çek — E2E-001 — Örnek Taşeron E2E").waitFor();
  check(await page.getByText("Vadesi geçti").first().isVisible(), "cheque recorded, past due date marked overdue");

  await page.getByRole("group", { name: "Durum değiştir" }).getByRole("button", { name: "Ödendi" }).click();
  await page.getByRole("button", { name: "Kaydet" }).click();
  await page.getByText("Çek durumu güncellendi").first().waitFor();
  await page.getByText("Bu çek kapandı; durumu değişmez").waitFor();
  const history = page.getByRole("table");
  check((await history.getByRole("row").count()) === 3, "history shows creation and the paid move");

  await page.getByRole("link", { name: "Çekler" }).first().click();
  await page.getByRole("table", { name: "Çekler" }).getByRole("cell", { name: "E2E-001" }).waitFor();
  check(!(await page.getByRole("table", { name: "Çekler" }).getByText("Vadesi geçti").count()), "paid cheque is no longer overdue");
  check(errors.length === 0, `no page errors (${errors.join("; ")})`);
} catch (error) {
  await page?.screenshot({ path: `${process.env.TMPDIR ?? "/tmp"}/buildowl-e2e/finance-failure.png` });
  throw error;
} finally {
  await browser.close();
}
