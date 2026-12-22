// Cost flow: budget → approval by the other user → expense → approval → project cost summary
// with the Excel report and the dashboard tile. Runs after contract.e2e.mjs (alphabetical).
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
  const context = await browser.newContext({ locale: "tr-TR", viewport: { width: 1400, height: 1000 } });
  const page = await context.newPage();
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(`${base}${path}`);
  await page.getByLabel("E-posta").fill(email);
  await page.getByLabel("Parola").fill(process.env.E2E_PASSWORD);
  await page.getByRole("button", { name: "Giriş yap", exact: true }).click();
  return page;
}

async function submitAndApproveElsewhere(page, approver) {
  const submitted = page.waitForResponse((r) => r.url().endsWith("/submit") && r.request().method() === "POST");
  await page.getByRole("toolbar").getByRole("button", { name: "Onaya gönder" }).click();
  check((await submitted).ok(), "document submitted");
  await page.getByRole("heading", { level: 1 }).getByText("Onayda").waitFor();
  const url = page.url();
  await page.context().close();
  const next = await login(approver, url.slice(base.length));
  page = next;
  await next.getByRole("toolbar").getByRole("button", { name: "Onayla" }).click();
  await next.getByRole("dialog").getByRole("button", { name: "Onayla" }).click();
  await next.getByRole("heading", { level: 1 }).getByText("Onaylı").waitFor();
  return next;
}

let page;
try {
  page = await login(process.env.E2E_EMAIL, "/cost");
  await page.getByRole("heading", { name: "Proje maliyeti" }).waitFor();
  await page.getByText("Bu projenin onaylı bütçesi yok").waitFor();
  check(true, "summary without budget");

  await page.getByRole("button", { name: "Bütçeler" }).click();
  await page.getByRole("button", { name: "Yeni bütçe" }).click();
  const amounts = page.getByRole("table", { name: "Gider türü tutarları" });
  const sample = new URL("../../../tests/fixtures/ornek_butce.xlsx", import.meta.url);
  await page.locator('input[type="file"]').setInputFiles(sample.pathname);
  const preview = page.getByRole("region", { name: "Excel önizlemesi" });
  await preview.getByText("Bu kodda gider türü yok").waitFor();
  await preview.getByRole("button", { name: "Tutarları forma aktar" }).click();
  await amounts.getByText("1.000.000,00 ₺").waitFor();
  await page.getByRole("button", { name: "Kaydet" }).click();
  await page.getByRole("heading", { level: 1 }).getByText("Taslak").waitFor();
  check(true, "amounts read from Excel, budget saved as draft");
  page = await submitAndApproveElsewhere(page, process.env.E2E_APPROVER);
  check(true, "budget approved by the other user");

  // the expense is prepared by the first user again (the approver may not approve own work)
  await page.context().close();
  page = await login(process.env.E2E_EMAIL, "/cost/expenses");
  await page.getByRole("button", { name: "Yeni gider" }).click();
  await page.getByLabel("Gider tarihi").fill("11.12.2026");
  await page.getByLabel("Gider türü", { exact: true }).click();
  await page.getByRole("option").first().click();
  await page.getByLabel("Açıklama").fill("Örnek ruhsat harcı E2E");
  await page.getByLabel("Tutar (KDV hariç)").fill("1000");
  await page.getByRole("button", { name: "Kaydet" }).click();
  await page.getByRole("heading", { level: 1 }).getByText("Taslak").waitFor();
  await page.getByText("1.200,00 ₺").waitFor();
  check(true, "expense saved with VAT-included amount 1.200,00");
  page = await submitAndApproveElsewhere(page, process.env.E2E_APPROVER);
  check(true, "expense approved by the other user");

  await page.goto(`${base}/cost`);
  const byCode = page.getByRole("table", { name: "Gider türüne göre" });
  await byCode.waitFor();
  const total = byCode.getByRole("row").filter({ has: page.getByText("Toplam", { exact: true }) });
  await total.getByText("1.000.000,00 ₺").waitFor();
  check(true, "summary shows the approved budget in the total row");
  const sources = page.getByRole("table", { name: "Taahhütler" });
  await sources.getByRole("row").filter({ hasText: "Gider" }).getByText("1.000,00 ₺").first().waitFor();
  check(true, "approved expense listed among commitments");
  const report = await page.getByRole("link", { name: "Excel indir" }).getAttribute("href");
  const xlsx = await page.request.get(`${base}${report}`);
  check(xlsx.ok() && (await xlsx.body()).length > 1000, "Excel report downloads");

  await page.goto(`${base}/`);
  await page.locator("[data-widget='cost.summary']").getByText("Bitiş tahmini").waitFor();
  check(true, "dashboard shows the cost tile");
  check(errors.length === 0, `no page errors (${errors.join("; ")})`);
} catch (error) {
  await page?.screenshot({ path: `${process.env.TMPDIR ?? "/tmp"}/buildowl-e2e/cost-failure.png` }).catch(() => {});
  throw error;
} finally {
  await browser.close();
}
