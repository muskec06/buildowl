// Company card details: contact, tracked document with validity and an attached file.
// Runs after contract.e2e.mjs (alphabetical), which creates "Örnek Taşeron E2E".
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const base = process.env.E2E_URL ?? "http://127.0.0.1:4173";
const browser = await chromium.launch();
const page = await browser.newPage({ locale: "tr-TR", viewport: { width: 1280, height: 1000 } });
const errors = [];
page.on("pageerror", (e) => errors.push(e.message));

function check(cond, message) {
  if (!cond) throw new Error(`e2e: ${message}`);
  console.log(`ok - ${message}`);
}

try {
  await page.goto(`${base}/supplier`);
  await page.getByLabel("E-posta").fill(process.env.E2E_EMAIL);
  await page.getByLabel("Parola").fill(process.env.E2E_PASSWORD);
  await page.getByRole("button", { name: "Giriş yap", exact: true }).click();
  const table = page.getByRole("table", { name: "Firmalar" });
  await table.getByRole("cell", { name: "Örnek Taşeron E2E" }).dblclick();
  await page.getByRole("heading", { name: "Örnek Taşeron E2E" }).waitFor();

  await page.getByRole("button", { name: "Kişi ekle" }).click();
  await page.getByLabel("Ad soyad").fill("Örnek Kişi");
  await page.getByLabel(/^Görev/).fill("Şantiye şefi");
  await page.getByRole("form", { name: "Kişi ekle" }).getByRole("button", { name: "Kaydet" }).click();
  await page.getByRole("cell", { name: "Şantiye şefi" }).waitFor();
  check(true, "contact added");

  await page.getByRole("button", { name: "Belge ekle" }).click();
  const form = page.getByRole("form", { name: "Belge ekle" });
  await form.getByLabel("Belge türü").click();
  await page.getByRole("option", { name: "Sigorta poliçesi" }).click();
  await form.getByLabel(/^Geçerlilik sonu/).fill("01.01.2026");
  await form.getByRole("button", { name: "Kaydet" }).click();
  const doc = page.getByRole("listitem", { name: "Sigorta poliçesi" });
  await doc.getByText("Süresi geçmiş").waitFor();
  check(true, "document recorded with its validity");

  const pdf = Buffer.from("%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n");
  await doc.locator("input[type=file]").setInputFiles({ name: "police.pdf", mimeType: "application/pdf", buffer: pdf });
  const link = doc.getByRole("link", { name: "police.pdf" });
  await link.waitFor();
  const download = await page.request.get(new URL(await link.getAttribute("href"), base).toString());
  check(download.ok() && (await download.body()).equals(pdf), "file attached to the document and downloaded intact");

  await doc.getByRole("button", { name: "Sil — Sigorta poliçesi" }).click();
  await page.getByText("Önce belgenin dosyalarını silin").waitFor();
  check(true, "document with files is kept");

  await page.getByRole("link", { name: "Firmalar" }).first().click();
  await table.getByText("1 süresi geçmiş belge").waitFor();
  check(true, "list warns about the expired document");
  check(errors.length === 0, `no page errors (${errors.join("; ")})`);
} catch (error) {
  await page.screenshot({ path: `${process.env.TMPDIR ?? "/tmp"}/buildowl-e2e/supplier-failure.png` });
  throw error;
} finally {
  await browser.close();
}
