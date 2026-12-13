// Assistant chat panel with the scripted fake provider (D-134): a question, the answer tied to
// a tool, the link to the source screen, today's usage; the period report draft (D-137).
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
  const context = await browser.newContext({ locale: "tr-TR" });
  page = await context.newPage();
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(`${base}/`);
  await page.getByLabel("E-posta").fill(process.env.E2E_EMAIL);
  await page.getByLabel("Parola").fill(process.env.E2E_PASSWORD);
  await page.getByRole("button", { name: "Giriş yap", exact: true }).click();

  await page.getByRole("button", { name: "Asistana sor" }).click();
  const panel = page.getByRole("complementary", { name: "Asistan" });
  await panel.getByText("Projeniz hakkında soru sorun").waitFor();
  check(true, "assistant panel opens from the header");

  await panel.getByLabel("Soru").fill("Bu projede açık borcumuz ne kadar?");
  await Promise.all([
    page.waitForResponse((r) => r.url().endsWith("/api/v1/assistant/chat") && r.status() === 200),
    panel.getByRole("button", { name: "Sor" }).click(),
  ]);
  await panel.getByText(/^contract\.claims: /).waitFor();
  check(true, "answer comes from a module tool");
  const source = panel.getByRole("list", { name: "Kaynak ekranlar" }).getByRole("link");
  check((await source.getAttribute("href")) === "/contract/claims", "answer links to the source screen");
  check(await panel.getByText("Bugün 1/30 soru").isVisible(), "today's usage shown");

  await source.click();
  await page.waitForURL(`${base}/contract/claims`);
  check(await panel.isVisible(), "panel stays open while moving to the screen");
  // period report draft: reached from the panel, built from the tools, exported to Word
  await panel.getByRole("link", { name: "Dönem raporu taslağı" }).click();
  await page.getByRole("heading", { name: "Dönem raporu taslağı" }).waitFor();
  await page.getByLabel("Dönem başı").fill("01.11.2026");
  await page.getByLabel("Dönem sonu").fill("30.11.2026");
  await page.getByLabel("Asistan özeti ekle").check();
  await page.getByRole("button", { name: "Taslak oluştur" }).click();
  const draft = page.getByRole("article", { name: "Taslak" });
  await draft.getByText("Dönemde hakediş yok.").waitFor();
  check(await draft.getByRole("heading", { name: "Özet" }).isVisible(), "draft with the assistant summary");
  check(await page.getByText(/01\.11\.2026 – 30\.11\.2026 dönem raporu/).isVisible(), "draft titled with the period");
  const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Word'e aktar" }).click()]);
  check(download.suggestedFilename().endsWith(".doc"), "draft exported as a Word file");

  await panel.getByRole("button", { name: "Asistanı kapat" }).click();
  check(!(await panel.isVisible()), "panel closes");
  check(errors.length === 0, `no page errors (${errors.join("; ")})`);
} catch (error) {
  await page?.screenshot({ path: `${process.env.TMPDIR ?? "/tmp"}/buildowl-e2e/assistant-failure.png` });
  throw error;
} finally {
  await browser.close();
}
