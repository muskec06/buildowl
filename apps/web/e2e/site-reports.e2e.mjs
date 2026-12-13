// Daily site report on a phone: a photo of the day → new report with crews, a machine and a
// progress line → submit → approval by the other user → the day view shows the report with its
// photo and progress; the dashboard shows the physical progress.
// Independent of the other files (uploads its own photo).
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium, devices } = require("playwright");

const base = process.env.E2E_URL ?? "http://127.0.0.1:4173";
const browser = await chromium.launch();
const errors = [];

function check(cond, message) {
  if (!cond) throw new Error(`e2e: ${message}`);
  console.log(`ok - ${message}`);
}

async function login(email, path) {
  const context = await browser.newContext({ ...devices["Pixel 7"], locale: "tr-TR", timezoneId: "Europe/Istanbul" });
  const page = await context.newPage();
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(`${base}${path}`);
  await page.getByLabel("E-posta").fill(email);
  await page.getByLabel("Parola").fill(process.env.E2E_PASSWORD);
  await page.getByRole("button", { name: "Giriş yap", exact: true }).click();
  return page;
}

let page;
try {
  // Work items of the progress scenario, entered on the project structure screen.
  page = await login(process.env.E2E_EMAIL, "/structure");
  await page.getByRole("heading", { name: "Proje yapısı" }).waitFor();
  for (const [code, name, unit, quantity, weight] of [
    ["E2E.1", "Örnek kalıp işleri", "m2", "200", "0,6"],
    ["E2E.2", "Örnek demir işleri", "", "", "0,4"],
  ]) {
    await page.getByRole("button", { name: "İş kalemi ekle" }).click();
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("Kod").fill(code);
    await dialog.getByLabel("Ad", { exact: true }).fill(name);
    if (unit) await dialog.getByLabel(/Birim/).fill(unit);
    if (quantity) await dialog.getByLabel(/Plan miktarı/).fill(quantity);
    await dialog.getByLabel(/Ağırlık/).fill(weight);
    await dialog.getByRole("button", { name: "Kaydet" }).click();
    await dialog.waitFor({ state: "detached" });
    await page.getByRole("table", { name: "İş kalemleri" }).getByText(name).waitFor();
  }
  check(true, "work items entered on the project structure screen");

  await page.goto(`${base}/site/photos/upload`);
  await page.getByRole("heading", { name: "Fotoğraf yükle" }).waitFor();
  const photo = await page.evaluate(() => {
    const canvas = document.createElement("canvas");
    canvas.width = 320;
    canvas.height = 240;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#8e44ad";
    ctx.fillRect(0, 0, 320, 240);
    return canvas.toDataURL("image/jpeg", 0.9).split(",")[1];
  });
  await page.getByLabel("Galeriden seç").setInputFiles([{ name: "RAPOR_0001.jpg", mimeType: "image/jpeg", buffer: Buffer.from(photo, "base64") }]);
  await page.getByText(/Yüklendi|Zaten yüklenmiş/).waitFor();
  check(true, "photo of the day uploaded");

  await page.goto(`${base}/site/reports`);
  await page.getByRole("heading", { name: "Günlük raporlar" }).waitFor();
  await page.getByRole("button", { name: "Yeni rapor" }).click();
  await page.getByRole("heading", { name: "Yeni günlük rapor" }).waitFor();
  await page.getByRole("button", { name: "Önceki günden kopyala" }).click();
  await page.getByText("Önceki rapor yok").waitFor();
  await page.getByRole("button", { name: "Ekip ekle" }).click();
  await page.getByLabel("Meslek / ekip").fill("Kalıpçı");
  await page.getByLabel("Kişi").fill("6");
  await page.getByRole("button", { name: "Makine ekle" }).click();
  await page.getByLabel("Makine").fill("Beton pompası");
  await page.getByLabel(/En düşük/).fill("4");
  await page.getByLabel(/En yüksek/).fill("11");
  await page.getByLabel(/Yapılan işler/).fill("Örnek: B blok döşeme betonu");
  await page.getByRole("button", { name: "İlerleme ekle" }).click();
  await page.getByRole("combobox", { name: "İş kalemi" }).click();
  await page.getByRole("option", { name: "E2E.1 Örnek kalıp işleri" }).click();
  await page.getByLabel("Bugüne kadar yapılan").fill("50");
  await page.getByText("%25,00").waitFor();
  check(true, "progress line computes completion from the quantity");
  await page.getByRole("button", { name: "Kaydet" }).click();
  const crew = page.getByRole("table", { name: "Ekipler" });
  await crew.getByText("Kalıpçı").waitFor();
  check(true, "report saved from the phone");
  const photos = page.getByRole("list", { name: "Günün fotoğrafları" });
  await photos.getByRole("img").first().waitFor();
  check(true, "day view shows the photos of that day");

  const submitted = page.waitForResponse((r) => r.url().endsWith("/submit") && r.request().method() === "POST");
  await page.getByRole("toolbar").getByRole("button", { name: "Onaya gönder" }).click();
  check((await submitted).ok(), "report submitted");
  await page.getByRole("heading", { level: 1 }).getByText("Onayda").waitFor();
  const url = page.url();
  await page.context().close();

  page = await login(process.env.E2E_APPROVER, url.slice(base.length));
  await page.getByRole("toolbar").getByRole("button", { name: "Onayla" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Onayla" }).click();
  await page.getByRole("heading", { level: 1 }).getByText("Onaylı").waitFor();
  check(await page.getByRole("heading", { level: 1 }).getByText(/GNR-/).isVisible(), "approved report gets its number");
  await page.getByRole("list", { name: "Günün fotoğrafları" }).getByRole("img").first().waitFor();
  check(true, "approved report is shown with its photos");
  await page.getByRole("table", { name: "İlerleme" }).getByText("50,000 m2").waitFor();
  check(true, "approved report lists its progress");

  // Physical progress: 0.6 × 25 % + 0.4 × 0 % = 15 %, on the dashboard and the summary.
  await page.goto(`${base}/`);
  await page.locator("[data-widget='site.progress']").getByText("%15,00").waitFor();
  check(true, "dashboard shows the project's physical progress");
  await page.goto(`${base}/site/progress`);
  await page.getByRole("table", { name: "İş kalemleri" }).getByText("Örnek demir işleri").waitFor();
  check(await page.getByText("%15,00").first().isVisible(), "progress summary shows the work items");

  await page.goto(`${base}/site/reports`);
  await page.getByRole("table", { name: "Günlük raporlar" }).getByText("Onaylı").waitFor();
  check(true, "list shows the approved report");
  check(errors.length === 0, `no page errors (${errors.join("; ")})`);
} catch (error) {
  await page?.screenshot({ path: `${process.env.TMPDIR ?? "/tmp"}/buildowl-e2e/site-reports-failure.png` }).catch(() => {});
  throw error;
} finally {
  await browser.close();
}
