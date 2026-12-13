// Contract closeout (D-127). Setup through the API: a fictional company, an approved contract
// and an approved claim. Then on screen, prepared by one user and approved by another:
// extra work order → current amount grows; retention release; final account → "Kapandı".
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
  await page.goto(`${base}/contract`);
  await page.getByLabel("E-posta").fill(email);
  await page.getByLabel("Parola").fill(process.env.E2E_PASSWORD);
  await page.getByRole("button", { name: "Giriş yap", exact: true }).click();
  await page.getByRole("heading", { name: "Sözleşmeler" }).waitFor();
  return page;
}

async function post(page, path, data = {}) {
  const res = await page.request.post(`${base}/api/v1${path}`, { data, headers: { "Idempotency-Key": crypto.randomUUID() } });
  if (!res.ok()) throw new Error(`e2e: POST ${path} → ${res.status()} ${await res.text()}`);
  return res.json();
}

/** The approver approves the document shown at `url` (another user prepared it). */
async function approveAt(url) {
  const approver = await login(process.env.E2E_APPROVER);
  await approver.goto(url);
  await approver.getByRole("toolbar").getByRole("button", { name: "Onayla" }).click();
  await approver.getByRole("dialog").getByRole("button", { name: "Onayla" }).click();
  await approver.getByRole("heading", { level: 1 }).getByText("Onaylı").waitFor();
  const heading = await approver.getByRole("heading", { level: 1 }).textContent();
  await approver.context().close();
  return heading ?? "";
}

/** Create a closeout draft from the contract page, open it and send it for approval. */
async function draftAndSubmit(page, button, fill, rowText) {
  const section = page.getByRole("region", { name: "Kapanış" });
  await section.getByRole("button", { name: button }).click();
  const dialog = page.getByRole("dialog");
  await fill(dialog);
  await dialog.getByRole("button", { name: "Kaydet" }).click();
  await dialog.waitFor({ state: "detached" });
  await rowText(section).click();
  await page.waitForURL(/\/contract\/closeout\//);
  const submitted = page.waitForResponse((r) => r.url().endsWith("/submit") && r.request().method() === "POST");
  await page.getByRole("toolbar").getByRole("button", { name: "Onaya gönder" }).click();
  check((await submitted).ok(), `${button} submitted`);
  return page.url();
}

let page;
try {
  page = await login(process.env.E2E_EMAIL);
  const shell = await (await page.request.get(`${base}/api/v1/shell`)).json();
  const projectId = shell.projects[0].id;
  const party = await post(page, "/parties", { name: "Örnek Kapanış Taşeronu", roles: ["subcontractor"] });
  const contract = await post(page, "/contract/contracts", {
    project_id: projectId, number: "E2E-KH", party_id: party.id, amount: "1000000.00",
  });
  await post(page, `/contract/contracts/${contract.id}/submit`);
  const approver = await login(process.env.E2E_APPROVER);
  await post(approver, `/documents/${contract.document_id}/approve`, { note: null });
  const claim = await post(approver, `/contract/contracts/${contract.id}/claims`, { period_end: "2026-11-30", gross: "400000.00" });
  await post(approver, `/contract/claims/${claim.claim.id}/submit`);
  await approver.context().close();
  await post(page, `/documents/${claim.document.id}/approve`, { note: null });
  check(true, "approved contract and claim prepared through the API");

  const contractUrl = `${base}/contract/${contract.id}`;
  await page.goto(contractUrl);
  const section = page.getByRole("region", { name: "Kapanış" });
  await section.waitFor();
  const releasable = (await section.getByText(/İade edilebilir teminat/).textContent()) ?? "";
  check(/\d/.test(releasable), `releasable retention shown (${releasable.trim()})`);

  // --- extra work order: +100.000 ---
  let url = await draftAndSubmit(
    page,
    "Ek iş emri",
    async (d) => {
      await d.getByLabel("Tutar").fill("100.000");
      await d.getByLabel("İşin tanımı").fill("Örnek ek iş");
    },
    (s) => s.getByRole("table", { name: "Ek iş emirleri" }).getByRole("link").first(),
  );
  check(/EKI-\d{4}-\d{4}/.test(await approveAt(url)), "extra work order approved and numbered");
  await page.goto(contractUrl);
  await page.getByText("1.100.000,00 ₺").first().waitFor();
  check(true, "approved extra work raises the current contract amount");

  // --- retention release: 1.000 ---
  url = await draftAndSubmit(
    page,
    "Teminat iadesi",
    (d) => d.getByLabel("Tutar").fill("1.000"),
    (s) => s.getByRole("table", { name: "Teminat iadeleri" }).getByRole("link").first(),
  );
  check(/TIA-\d{4}-\d{4}/.test(await approveAt(url)), "retention release approved and numbered");

  // --- final account → closed ---
  await page.goto(contractUrl);
  await section.getByRole("button", { name: "Kesin hesap" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Kaydet" }).click();
  await page.getByRole("dialog").waitFor({ state: "detached" });
  await section.getByText("700.000,00 ₺").first().waitFor(); // work not done: 1.100.000 − 400.000
  check(true, "final account draft shows the work not done")
  await section.getByRole("link", { name: "Kesin hesap" }).click();
  await page.waitForURL(/\/contract\/closeout\//);
  const submitted = page.waitForResponse((r) => r.url().endsWith("/submit") && r.request().method() === "POST");
  await page.getByRole("toolbar").getByRole("button", { name: "Onaya gönder" }).click();
  check((await submitted).ok(), "final account submitted");
  check(/KHS-\d{4}-\d{4}/.test(await approveAt(page.url())), "final account approved and numbered");
  await page.goto(contractUrl);
  await section.getByText("Kapandı").waitFor();
  check(!(await section.getByRole("button", { name: "Ek iş emri" }).count()), "closed contract takes no more extra work");
  check(errors.length === 0, `no page errors (${errors.join("; ")})`);
} catch (error) {
  await page?.screenshot({ path: `${process.env.TMPDIR ?? "/tmp"}/buildowl-e2e/closeout-failure.png` });
  throw error;
} finally {
  await browser.close();
}
