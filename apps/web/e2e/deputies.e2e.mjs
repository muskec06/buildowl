// Approval deputy: the approver chooses one, the deputy (a reader) approves in their name, the
// document shows both, and the approver ends it.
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

async function login(email) {
  const context = await browser.newContext({ locale: "tr-TR" });
  const page = await context.newPage();
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(base);
  await page.getByLabel("E-posta").fill(email);
  await page.getByLabel("Parola").fill(process.env.E2E_PASSWORD);
  await page.getByRole("button", { name: "Giriş yap", exact: true }).click();
  await page.getByRole("navigation", { name: "Menü" }).waitFor();
  return page;
}

let page;
try {
  const preparer = (page = await login(process.env.E2E_EMAIL));
  await page.goto(`${base}/procurement/requests/new`);
  const made = await page.evaluate(async () => {
    const get = async (path) => (await fetch(`/api/v1/${path}`)).json();
    const post = async (path, body) => {
      const r = await fetch(`/api/v1/${path}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      if (!r.ok) throw new Error(`${path}: ${r.status} ${await r.text()}`);
      return r.json();
    };
    const [project] = (await get("shell")).projects;
    const [code] = await get("cost-codes");
    const lines = [{ description: "Örnek malzeme", quantity: "1", unit: "ad", cost_code_id: code.id }];
    const { request } = await post("procurement/requests", { project_id: project.id, request_date: "2026-12-01", lines });
    await post(`procurement/requests/${request.id}/submit`, {});
    return request.id;
  });

  const approver = (page = await login(process.env.E2E_APPROVER));
  await page.goto(`${base}/approvals`);
  await page.getByRole("button", { name: "Vekâlet" }).click();
  await page.getByRole("button", { name: "Vekil seç" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Vekil", { exact: true }).click();
  await page.getByRole("option", { name: "E2E Vekil" }).click();
  await dialog.getByLabel("Bitiş (dahil)").fill("31.12.2099");
  await dialog.getByRole("button", { name: "Kaydet" }).click();
  await dialog.getByText("Tarihler geçersiz").waitFor();
  check(true, "a deputy for longer than a year is refused at the field");
  const end = new Date(Date.now() + 3 * 86_400_000).toLocaleDateString("tr-TR", { day: "2-digit", month: "2-digit", year: "numeric" });
  await dialog.getByLabel("Bitiş (dahil)").fill(end);
  await dialog.getByRole("button", { name: "Kaydet" }).click();
  await page.getByRole("table", { name: "Onay vekâleti" }).getByText("Geçerli").waitFor();
  check(true, "the approver chose a deputy");

  page = await login(process.env.E2E_DEPUTY);
  await page.getByRole("button", { name: /^Bildirimler/ }).click();
  await page.getByText(/E2E Onaycı sizi vekil seçti/).waitFor();
  check(true, "the deputy was told");
  await page.goto(`${base}/procurement/requests/${made}`);
  await page.getByText("Bu belgeyi E2E Onaycı adına onaylayacaksınız").waitFor();
  await page.getByRole("toolbar").getByRole("button", { name: "Onayla" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Onayla" }).click();
  await page.getByText("· E2E Onaycı adına").waitFor();
  check(true, "the deputy approved in the approver's name and the step shows it");

  page = approver;
  await page.getByRole("button", { name: "Bitir — E2E Vekil" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Bitir" }).click();
  await page.getByRole("table", { name: "Onay vekâleti" }).getByText("Bitti", { exact: true }).first().waitFor();
  check(true, "the approver ended it");
  await preparer.close();
  check(errors.length === 0, `no page errors (${errors.join("; ")})`);
} catch (error) {
  await page.screenshot({ path: `${process.env.TMPDIR ?? "/tmp"}/buildowl-e2e/failure.png` });
  throw error;
} finally {
  await browser.close();
}
