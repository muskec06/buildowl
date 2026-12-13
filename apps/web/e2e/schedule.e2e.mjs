// Schedule: two activities → a finish-to-start link → the Gantt shows the arrow and the
// critical path → moving a bar asks first → baseline saved and drawn → MS Project XML import.
// Independent of the other files.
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
  const context = await browser.newContext({ locale: "tr-TR", timezoneId: "Europe/Istanbul", viewport: { width: 1360, height: 900 } });
  page = await context.newPage();
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(`${base}/schedule`);
  await page.getByLabel("E-posta").fill(process.env.E2E_EMAIL);
  await page.getByLabel("Parola").fill(process.env.E2E_PASSWORD);
  await page.getByRole("button", { name: "Giriş yap", exact: true }).click();
  await page.getByRole("heading", { name: "İş programı" }).waitFor();
  check(await page.getByRole("link", { name: "İş programı" }).first().isVisible(), "menu shows the schedule");

  for (const [code, name, duration] of [
    ["E2E-A", "Örnek kazı", "3"],
    ["E2E-B", "Örnek temel betonu", "2"],
  ]) {
    await page.getByRole("button", { name: "Aktivite ekle" }).first().click();
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("Kod").fill(code);
    await dialog.getByLabel("Aktivite", { exact: true }).fill(name);
    await dialog.getByLabel(/^Süre/).fill(duration);
    await dialog.getByRole("button", { name: "Kaydet" }).click();
    await dialog.waitFor({ state: "detached" });
    await page.getByRole("table", { name: "Aktiviteler" }).getByText(name).waitFor();
  }
  check(true, "activities added");

  // E2E-B waits for E2E-A.
  await page.getByRole("button", { name: "Düzenle — E2E-B" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Öncül aktivite").click();
  await page.getByRole("option", { name: /E2E-A/ }).click();
  await dialog.getByRole("button", { name: "Öncül ekle" }).click();
  await dialog.getByRole("table", { name: "Öncüller" }).getByText(/E2E-A/).waitFor();
  await dialog.getByRole("button", { name: "Vazgeç" }).click();
  await dialog.waitFor({ state: "detached" });
  const row = page.getByRole("table", { name: "Aktiviteler" }).getByRole("row").filter({ hasText: "E2E-B" });
  await row.getByText("E2E-A").waitFor();
  check(true, "dependency added");

  const plot = page.getByTestId("gantt-plot");
  check((await plot.locator("path[marker-end]").count()) >= 1, "Gantt draws the link arrow");
  check((await page.getByTestId("gantt-bar-E2E-B").getAttribute("data-critical")) === "true", "Gantt marks the critical path");
  const [aStart, bStart] = await Promise.all(
    ["E2E-A", "E2E-B"].map(async (c) => Number(await page.getByTestId(`gantt-bar-${c}`).locator("rect").first().getAttribute("x"))),
  );
  check(bStart > aStart, "successor starts after its predecessor");

  // Moving a bar (keyboard) asks before saving.
  const label = page.getByRole("button", { name: /^E2E-B Örnek temel betonu/ });
  await label.focus();
  await page.keyboard.press("ArrowRight");
  const move = page.getByRole("dialog", { name: "Başlangıcı değiştir" });
  await move.waitFor();
  await move.getByRole("button", { name: "Onayla" }).click();
  await move.waitFor({ state: "detached" });
  check(true, "moving a bar asks, then saves");

  await page.getByRole("button", { name: "Temel planı kaydet" }).click();
  await page.getByRole("dialog", { name: "Temel planı kaydet" }).getByRole("button", { name: "Onayla" }).click();
  await page.getByTestId("gantt-baseline-E2E-A").waitFor();
  check(true, "baseline saved and drawn");
  await page.getByText("Bugün planlanan").first().waitFor();
  check(true, "plan screen shows the planned vs actual curve");
  await page.goto(`${base}/`);
  await page.locator('[data-widget="schedule.curve"]').getByText("Bugün planlanan").waitFor();
  check(true, "dashboard shows the schedule curve tile");
  // MS Project XML import: preview, apply, the tasks show on the Gantt.
  await page.goto(`${base}/schedule`);
  await page.getByRole("button", { name: "İçe aktar" }).click();
  await page.getByRole("heading", { name: "İçe aktar" }).waitFor();
  const sample = new URL("../../../tests/fixtures/ornek_is_plani.xml", import.meta.url);
  await page.locator('input[type="file"]').setInputFiles(sample.pathname);
  const preview = page.getByRole("table", { name: "Önizleme" });
  await preview.getByText("Örnek perde duvarı").first().waitFor();
  check((await preview.getByText("Hatalı").count()) === 2, "import preview lists changes and skipped rows");
  await page.getByRole("button", { name: "Uygula" }).click();
  await page.getByTestId("gantt-bar-1.3").waitFor();
  check((await page.getByTestId("gantt-baseline-1.1").count()) === 1, "imported plan shows on the Gantt with its baseline");
  check(errors.length === 0, `no page errors (${errors.join("; ")})`);
} catch (error) {
  await page?.screenshot({ path: `${process.env.TMPDIR ?? "/tmp"}/buildowl-e2e/schedule-failure.png` }).catch(() => {});
  throw error;
} finally {
  await browser.close();
}
