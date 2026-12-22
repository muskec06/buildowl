// Procurement flow: request → approval → two quotes → comparison → order → approval by the
// other user → partial delivery → payment allocated to the order; the company page lists the
// order. Runs after contract.e2e.mjs / finance.e2e.mjs (alphabetical): "Örnek Taşeron E2E" exists.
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

async function pick(page, label, option) {
  await page.getByLabel(label, { exact: true }).click();
  if (option) await page.getByRole("option", { name: option }).click();
  else await page.getByRole("option").first().click();
}

async function submitAndApproveElsewhere(page, approver) {
  const submitted = page.waitForResponse((r) => r.url().endsWith("/submit") && r.request().method() === "POST");
  await page.getByRole("toolbar").getByRole("button", { name: "Onaya gönder" }).click();
  check((await submitted).ok(), "document submitted");
  await page.getByRole("heading", { level: 1 }).getByText("Onayda").waitFor();
  const url = page.url();
  await page.context().close();
  const next = await login(approver, url.slice(base.length));
  await next.getByRole("toolbar").getByRole("button", { name: "Onayla" }).click();
  await next.getByRole("dialog").getByRole("button", { name: "Onayla" }).click();
  await next.getByRole("heading", { level: 1 }).getByText("Onaylı").waitFor();
  return next;
}

async function quote(page, firm, prices) {
  await page.getByRole("button", { name: "Teklif ekle" }).click();
  await pick(page, "Firma", firm);
  for (const [line, price] of Object.entries(prices)) {
    await page.getByLabel(`Birim fiyat (KDV hariç) — ${line}`).fill(price);
  }
  const saved = page.waitForResponse((r) => r.url().endsWith("/procurement/quotes") && r.request().method() === "POST");
  await page.getByRole("button", { name: "Teklifi kaydet" }).click();
  check((await saved).ok(), `quote of ${firm} saved`);
}

let page;
try {
  page = await login(process.env.E2E_EMAIL, "/supplier");
  await page.getByRole("button", { name: "Yeni firma" }).click();
  await page.getByLabel("Firma adı").fill("Örnek Tedarikçi E2E");
  await page.getByLabel("Tedarikçi").check();
  await page.getByRole("button", { name: "Kaydet" }).click();
  await page.getByRole("heading", { name: "Örnek Tedarikçi E2E" }).waitFor();

  await page.getByRole("link", { name: "Satın alma", exact: true }).click();
  await page.getByRole("heading", { name: "Satın alma talepleri" }).waitFor();
  await page.getByRole("button", { name: "Yeni talep" }).click();
  await page.getByLabel("Talep tarihi").fill("11.12.2026");
  await page.getByLabel("Malzeme / hizmet 1").fill("Çimento");
  await page.getByLabel("Miktar 1").fill("10");
  await page.getByLabel("Birim 1").fill("ton");
  await pick(page, "Gider türü 1");
  await page.getByRole("button", { name: "Kalem ekle" }).click();
  await page.getByLabel("Malzeme / hizmet 2").fill("Kum");
  await page.getByLabel("Miktar 2").fill("2,5");
  await page.getByLabel("Birim 2").fill("m3");
  await pick(page, "Gider türü 2");
  await page.getByRole("button", { name: "Kaydet" }).click();
  await page.getByText("Satın alma talebi — 11.12.2026").waitFor();
  check(!(await page.getByText("Onay tutarı").count()), "request header shows no approval amount");
  check(await page.getByText("Teklifler talep onaylandıktan sonra girilir").isVisible(), "request saved; quotes wait for approval");
  page = await submitAndApproveElsewhere(page, process.env.E2E_APPROVER);

  await quote(page, "Örnek Taşeron E2E", { Çimento: "2.500", Kum: "400" });
  await quote(page, "Örnek Tedarikçi E2E", { Çimento: "2.400" });
  await page.getByText("Eksik teklif").waitFor();
  check(await page.getByText("En uygun teklif").isVisible(), "incomplete quote marked; complete one is the best");
  check((await page.getByText("En düşük").count()) === 2, "lowest price marked per line");

  await page.getByRole("button", { name: "Teklifi düzenle — Örnek Tedarikçi E2E" }).click();
  const price = page.getByLabel("Birim fiyat (KDV hariç) — Çimento");
  check((await price.inputValue()).startsWith("2.400"), "the edit form opens with the quoted price");
  await price.fill("2.450");
  await page.getByRole("button", { name: "Teklifi kaydet" }).click();
  await page.getByText("24.500,00 ₺").first().waitFor();
  check(true, "a quote's price is corrected in place");

  await page.getByRole("button", { name: "Siparişe dönüştür — Örnek Taşeron E2E" }).click();
  await page.getByText(/^Satın alma siparişi — Örnek Taşeron E2E/).waitFor();
  check(await page.getByText("31.200,00 ₺").first().isVisible(), "order copies the quote (31.200,00 ₺ incl. VAT)");
  page = await submitAndApproveElsewhere(page, process.env.E2E_EMAIL);
  const number = ((await page.getByRole("heading", { level: 1 }).textContent()) ?? "").match(/SPR-\d{4}-\d{4}/)?.[0];
  check(Boolean(number), `order approved by the other user (${number})`);

  await page.getByRole("button", { name: "Teslim gir" }).click();
  await page.getByLabel("Teslim miktarı — Çimento").fill("4");
  await page.getByLabel(/^İrsaliye no/).fill("IRS-E2E-1");
  await page.getByRole("button", { name: "Teslimi kaydet" }).click();
  const deliveries = page.getByRole("table", { name: "Teslimler" });
  await deliveries.getByRole("cell", { name: "IRS-E2E-1" }).waitFor();
  const lines = page.getByRole("table").filter({ hasText: "Teslim alınan" });
  const cement = lines.getByRole("row").filter({ hasText: "Çimento" });
  await cement.getByRole("cell", { name: "4", exact: true }).waitFor();
  check(await cement.getByRole("cell", { name: "6", exact: true }).isVisible(), "partial delivery: 4 ton in, 6 ton open");

  await page.goto(`${base}/finance`);
  await page.getByRole("button", { name: "Yeni ödeme" }).click();
  await pick(page, "Firma", "Örnek Taşeron E2E");
  await page.getByLabel("Ödeme tarihi").fill("14.12.2026");
  await page.getByLabel(/^Tutar/).fill("10.000");
  const orderRow = page.getByLabel(`Bu ödemeden — Sipariş ${number}`);
  await orderRow.fill("10.000");
  await orderRow.blur();
  await page.getByRole("button", { name: "Kaydet" }).click();
  await page.getByText("Ödeme — Örnek Taşeron E2E — 14.12.2026").waitFor();
  check(await page.getByRole("cell", { name: `Sipariş ${number}` }).isVisible(), "payment allocated to the order");

  await page.goto(`${base}/supplier`);
  await page.getByRole("table", { name: "Firmalar" }).getByRole("cell", { name: "Örnek Taşeron E2E" }).click();
  const orders = page.getByRole("table", { name: "Satın alma siparişleri" });
  await orders.getByRole("cell", { name: number }).waitFor();
  check(true, "company page lists the order");

  await page.getByRole("button", { name: "Değerlendir" }).click();
  const form = page.getByRole("form", { name: "Değerlendir" });
  for (const [criterion, value] of [["Kalite", "5"], ["Zamanında teslim", "3"], ["Fiyat", "4"], ["İletişim", "4"]]) {
    await form.getByLabel(criterion, { exact: true }).click();
    await page.getByRole("option", { name: value, exact: true }).click();
  }
  await form.getByRole("button", { name: "Kaydet" }).click();
  const evaluations = page.getByRole("table", { name: "Performans değerlendirme" });
  await evaluations.getByRole("cell", { name: "4,00 / 5" }).waitFor();
  check(true, "evaluation saved; average 4,00 / 5");
  check(errors.length === 0, `no page errors (${errors.join("; ")})`);
} catch (error) {
  await page?.screenshot({ path: `${process.env.TMPDIR ?? "/tmp"}/buildowl-e2e/procurement-failure.png` });
  throw error;
} finally {
  await browser.close();
}
