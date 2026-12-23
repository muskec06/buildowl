// Company card from the Firmalar screen (fictional name), then the contract flow:
// create → edit → submit (preparer) → approve (another user);
// then a claim on it: live preview → save (same figures) → submit → approve (the other user).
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

let page;
try {
  page = await login(process.env.E2E_EMAIL);
  await page.getByRole("link", { name: "Firmalar" }).click();
  await page.getByRole("button", { name: "Yeni firma" }).click();
  await page.getByLabel("Firma adı").fill("Örnek Taşeron E2E");
  await page.getByLabel("Taşeron").check();
  await page.getByLabel(/^Kategoriler/).fill("Kaba inşaat");
  await page.getByRole("button", { name: "Kaydet" }).click();
  await page.getByRole("heading", { name: "Örnek Taşeron E2E" }).waitFor();
  check(await page.getByText("Kaba inşaat").isVisible(), "company card created from the screen");
  await page.getByRole("link", { name: "Sözleşmeler" }).click();
  await page.getByRole("button", { name: "Yeni sözleşme" }).click();
  await page.getByLabel("Sözleşme no").fill("E2E-1");
  await page.getByLabel("Firma").click();
  await page.getByRole("option", { name: "Örnek Taşeron E2E" }).click();
  await page.getByLabel("Sözleşme bedeli").fill("1.250.000,50");
  await page.getByLabel(/Damga vergisi/).fill("0,948");
  await page.getByLabel(/Bitiş tarihi/).fill("31.03.2027");
  await page.getByRole("button", { name: "Kaydet" }).click();
  await page.getByText("Sözleşme — E2E-1 — Örnek Taşeron E2E").waitFor();
  check(await page.getByText("1.250.000,50 ₺").first().isVisible(), "created contract shows its amount");

  await page.getByRole("toolbar").getByRole("button", { name: "Düzenle" }).click();
  const amount = page.getByLabel("Sözleşme bedeli");
  await amount.fill("1.300.000");
  await page.getByRole("button", { name: "Kaydet" }).click();
  await page.getByText("1.300.000,00 ₺").first().waitFor();
  check(true, "draft edit saved (PATCH)");

  await page.getByRole("toolbar").getByRole("button", { name: "Onaya gönder" }).click();
  await page.getByText("Onaya gönderildi", { exact: true }).first().waitFor();
  await page.getByRole("heading", { level: 1 }).getByText("Onayda").waitFor();
  check(!(await page.getByRole("toolbar").getByRole("button", { name: "Onayla" }).count()), "preparer cannot approve");
  const url = page.url();
  await page.context().close();

  page = await login(process.env.E2E_APPROVER);
  await page.goto(url);
  await page.getByRole("toolbar").getByRole("button", { name: "Onayla" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Onayla" }).click();
  await page.getByRole("heading", { level: 1 }).getByText("Onaylı").waitFor();
  const number = await page.getByRole("heading", { level: 1 }).textContent();
  check(/SOZ-\d{4}-\d{4}/.test(number ?? ""), `approved by another user, numbered (${number})`);

  // --- claim, prepared by the approver, approved by the first user ---
  await page.getByRole("button", { name: "Hakediş ekle" }).click();
  await page.getByLabel("Dönem sonu").fill("30.11.2026");
  await page.getByLabel("Brüt", { exact: true }).fill("250.000");
  const preview = page.getByRole("complementary", { name: "Canlı hesap" });
  const payable = preview.locator("[data-calc=payable]");
  await payable.filter({ hasText: "₺" }).waitFor();
  const previewed = await payable.textContent();
  const gross = await preview.locator("[data-calc=gross]").textContent();
  check(gross === "250.000,00 ₺", `preview shows the gross (${gross}), payable ${previewed}`);
  await page.getByRole("button", { name: "Kaydet" }).click();
  await page.getByText("Hesap dökümü").waitFor();
  const saved = await page.locator("[data-calc=payable]").textContent();
  check(saved === previewed, `saved claim equals the preview (${saved})`);
  // Wait for the server's answer: closing the context earlier would cancel the request.
  const submitted = page.waitForResponse((r) => r.url().endsWith("/submit") && r.request().method() === "POST");
  await page.getByRole("toolbar").getByRole("button", { name: "Onaya gönder" }).click();
  check((await submitted).ok(), "claim submitted");
  await page.getByRole("heading", { level: 1 }).getByText("Onayda").waitFor();
  const claimUrl = page.url();
  await page.context().close();

  page = await login(process.env.E2E_EMAIL);
  await page.getByRole("link", { name: /^Onaylar/ }).click();
  await page.getByRole("list", { name: "Onayımı bekleyenler" }).getByRole("link", { name: /^Hakediş — / }).click();
  await page.waitForURL(claimUrl);
  check(true, "inbox lists the claim and opens it");

  await page.getByRole("tab", { name: "Ekler" }).click();
  const pdf = Buffer.from("%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n");
  await page.locator("input[type=file]").setInputFiles({ name: "fatura.pdf", mimeType: "application/pdf", buffer: pdf });
  const link = page.getByRole("link", { name: "fatura.pdf" });
  await link.waitFor();
  const download = await page.request.get(new URL(await link.getAttribute("href"), base).toString());
  check(download.ok() && (await download.body()).equals(pdf), "attachment uploaded and downloaded intact");

  await page.getByRole("toolbar").getByRole("button", { name: "Onayla" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Onayla" }).click();
  await page.getByRole("heading", { level: 1 }).getByText("Onaylı").waitFor();
  const claimNo = await page.getByRole("heading", { level: 1 }).textContent();
  check(/HKD-\d{4}-\d{4}/.test(claimNo ?? ""), `claim approved and numbered (${claimNo})`);

  // The browser's own dialog cannot be driven: look at the page as it is when it opens.
  await page.evaluate(() => {
    window.print = () => (window.printed = true);
  });
  await page.getByRole("button", { name: "Yazdır" }).click();
  await page.waitForFunction(() => window.printed);
  await page.emulateMedia({ media: "print" });
  const sheet = page.getByTestId("print-sheet");
  const paper = await sheet.innerText();
  check(await sheet.isVisible() && !(await page.getByRole("toolbar").isVisible()), "only the paper copy is printed");
  check(paper.includes(previewed) && paper.includes("E2E Kullanıcı") && paper.includes("E2E Onaycı"), "paper copy carries the same payable, preparer and approver");
  check(!paper.includes("TASLAK"), "an approved claim is not marked as a draft");
  await page.emulateMedia({ media: "screen" });
  await page.evaluate(() => window.dispatchEvent(new Event("afterprint")));
  await sheet.waitFor({ state: "detached" });

  await page.getByRole("link", { name: "Hakedişler" }).click();
  await page.getByRole("table", { name: "Hakedişler" }).getByRole("cell", { name: "E2E-1" }).waitFor();
  check(true, "project claim list shows the claim with its contract number");
  await page.goBack();

  await page.getByRole("link", { name: /Sözleşme E2E-1/ }).click();
  await page.getByRole("cell", { name: "30.11.2026" }).waitFor();
  check(await page.getByText("250.000,00 ₺").first().isVisible(), "contract summary counts the approved claim");

  await page.getByRole("link", { name: "Sözleşmeler" }).first().click();
  await page.getByRole("cell", { name: "E2E-1" }).waitFor();
  check(true, "list shows the approved contract");
  const [listFile] = await Promise.all([page.waitForEvent("download"), page.getByRole("link", { name: "Excel" }).click()]);
  const bytes = (await import("node:fs")).readFileSync(await listFile.path());
  check(bytes.subarray(0, 2).toString() === "PK" && listFile.suggestedFilename() === "sozlesmeler.xlsx", "contract list exports to Excel");

  await page.keyboard.press("Control+k");
  await page.getByRole("combobox").fill("e2e-1");
  await page.getByRole("option", { name: /^E2E-1.*Sözleşme/ }).click();
  await page.waitForURL(/\/contract\/[0-9a-f-]{36}$/);
  check(true, "the search box opens a contract by its number");
  check(errors.length === 0, `no page errors (${errors.join("; ")})`);
} catch (error) {
  await page?.screenshot({ path: `${process.env.TMPDIR ?? "/tmp"}/buildowl-e2e/contract-failure.png` });
  throw error;
} finally {
  await browser.close();
}
