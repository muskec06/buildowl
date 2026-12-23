// Every screen in a real browser on the large data of scripts/volume.py (scripts/screens.sh).
// Per screen: time until it is complete, the longest freeze of the page and the size of the
// document, on a desktop and on a phone with a four times slower processor. Limits come from
// MAX_FREEZE_MS / MAX_NODES; an error on a page always fails, and so does a serious accessibility
// fault (axe, WCAG 2.1 A and AA; the phone runs in dark mode, so both themes are read).
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium, devices } = require("playwright");

const base = process.env.E2E_URL ?? "http://127.0.0.1:4173";
const maxFreeze = Number(process.env.MAX_FREEZE_MS ?? 0);
const maxNodes = Number(process.env.MAX_NODES ?? 0);
const only = process.env.ONLY;
const problems = [];
const axe = readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");

const settle = async (page) => {
  await page.waitForLoadState("networkidle");
  await page.waitForFunction(() => !document.querySelector('[aria-busy="true"]'), null, { timeout: 60000 });
  await page.evaluate(() => new Promise((done) => requestAnimationFrame(() => setTimeout(done, 0))));
};

async function open(browser, device) {
  const context = await browser.newContext({ ...device, locale: "tr-TR", timezoneId: "Europe/Istanbul", serviceWorkers: "block" });
  await context.addInitScript(() => {
    window.__tasks = [];
    new PerformanceObserver((list) => window.__tasks.push(...list.getEntries().map((e) => e.duration))).observe({ type: "longtask", buffered: true });
  });
  const page = await context.newPage();
  await page.goto(base);
  await page.getByLabel("E-posta").waitFor();
  for (const fault of await faults(page)) problems.push(`sign-in: ${fault}`);
  await page.getByLabel("E-posta").fill(process.env.E2E_EMAIL);
  await page.getByLabel("Parola").fill(process.env.E2E_PASSWORD);
  await page.getByRole("button", { name: "Giriş yap", exact: true }).click();
  await page.getByLabel("E-posta").waitFor({ state: "detached" });
  await settle(page);
  return page;
}

/** Serious and critical faults of the page: rule, first element, how many. */
async function faults(page) {
  // A list being refreshed is dimmed for a moment, and a refresh may start while axe reads the
  // page: what it finds must still be there once the page has settled.
  if ((await audit(page)).length === 0) return [];
  await page.waitForLoadState("networkidle");
  await page.waitForTimeout(1500);
  return audit(page);
}

async function audit(page) {
  await page.waitForFunction(() => !document.querySelector("[aria-busy=true]"), null, { timeout: 15000 });
  await page.evaluate(axe);
  const found = await page.evaluate(async () => {
    const tags = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"];
    const { violations } = await window.axe.run(document, { runOnly: tags, resultTypes: ["violations"] });
    return violations
      .filter((v) => v.impact === "serious" || v.impact === "critical")
      .map((v) => ({ id: v.id, count: v.nodes.length, target: v.nodes[0].target.join(" "), why: v.nodes[0].any[0]?.message ?? v.nodes[0].html.slice(0, 160) }));
  });
  return found.map((f) => `axe ${f.id} x${f.count}: ${f.target} (${f.why})`);
}

/** One record id of each kind, from the lists the caller sees. */
async function records(page) {
  return page.evaluate(async () => {
    const get = async (path) => (await fetch(`/api/v1/${path}`)).json();
    const first = async (path) => (await get(path)).items[0].id;
    const contract = await first("contract/contracts");
    const project = (await get("contract/contracts")).items[0].project_id;
    return {
      contract,
      claim: await first(`contract/claims?contract_id=${contract}`),
      budget: (await get("cost/budgets"))[0]?.id,
      expense: await first("cost/expenses"),
      payment: await first("finance/payments"),
      cheque: await first("finance/cheques"),
      request: await first("procurement/requests"),
      order: await first("procurement/orders"),
      report: await first(`site/reports?project_id=${project}`),
      punch: await first(`site/punch?project_id=${project}`),
      party: (await get("parties"))[0].id,
    };
  });
}

const screens = (r) => [
  "/", "/approvals", "/approvals/deputies", "/projects", "/structure", "/system", "/admin/users", "/admin/projects", "/admin/settings", "/admin/cost-codes", "/admin/approval-rules", "/admin/modules", "/admin/audit", "/account", "/settings/notifications", "/assistant/report",
  "/contract", "/contract/claims", `/contract/${r.contract}`, `/contract/${r.contract}/claims/new`, "/contract/new",
  `/contract/claims/${r.claim}`,
  "/cost", "/cost/budgets", ...(r.budget ? [`/cost/budgets/${r.budget}`] : []), "/cost/budgets/new", "/cost/expenses", `/cost/expenses/${r.expense}`, "/cost/expenses/new",
  "/finance", `/finance/payments/${r.payment}`, "/finance/payments/new", "/finance/cheques", `/finance/cheques/${r.cheque}`, "/finance/cheques/new",
  "/procurement", `/procurement/requests/${r.request}`, "/procurement/requests/new", "/procurement/orders", `/procurement/orders/${r.order}`, "/procurement/orders/new",
  "/schedule", "/schedule/import",
  "/site/photos", "/site/photos/upload", "/site/reports", `/site/reports/${r.report}`, "/site/reports/new", "/site/progress", "/site/punch", `/site/punch/${r.punch}`, "/site/punch/new",
  "/supplier", `/supplier/${r.party}`, "/supplier/new",
];

/** Sort by the first column: its header, or the sort list on a phone. */
async function sortFirst(page) {
  if (page.viewportSize().width >= 768) return page.getByRole("columnheader").getByRole("button").first().click();
  await page.getByRole("button", { name: "Filtre ve sıralama" }).click();
  await page.getByRole("combobox", { name: "Sıralama" }).click();
  return page.getByRole("option").nth(1).click();
}

/** Work in a long list: filter it, sort it (by the server where the list is long), scroll to its end. */
const actions = {
  "/contract/claims filter": ["/contract/claims", async (page) => page.getByRole("searchbox").first().fill("K-01")],
  "/contract/claims sort": ["/contract/claims", sortFirst],
  "/finance sort": ["/finance", sortFirst],
  "/site/reports filter": ["/site/reports", async (page) => page.getByRole("searchbox").first().fill("2024")],
  "/schedule scroll": ["/schedule", async (page) => {
    const chart = page.locator("figure div.overflow-auto").first();
    await chart.evaluate((el) => el.scrollTo(0, el.scrollHeight));
    await settle(page);
    // The last activity is drawn where the scroll ended.
    const inside = await chart.evaluate((el) => el.querySelector("li:last-child").getBoundingClientRect().top < el.getBoundingClientRect().bottom);
    if (!inside) throw new Error("the end of the program is not drawn");
    if (process.env.SHOTS) await page.screenshot({ path: `${process.env.SHOTS}/schedule-${page.viewportSize().width}.png` });
  }],
  "/site/photos scroll": ["/site/photos", async (page) => {
    for (let i = 0; i < 20; i += 1) {
      await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
      await page.waitForTimeout(150);
    }
  }],
};

async function run(name, device, slow) {
  const browser = await chromium.launch();
  const page = await open(browser, device);
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("response", (r) => r.status() >= 400 && errors.push(`${r.status()} ${new URL(r.url()).pathname}`));
  const cdp = await page.context().newCDPSession(page);
  const ids = await records(page);
  await cdp.send("Emulation.setCPUThrottlingRate", { rate: slow });
  const rows = [];
  const measure = async (label, act) => {
    errors.length = 0;
    const start = Date.now();
    try {
      await act();
      await settle(page);
    } catch (e) {
      errors.push(e.message.split("\n")[0]);
    }
    const ms = Date.now() - start;
    const facts = await page.evaluate(() => ({
      freeze: Math.round(Math.max(0, ...window.__tasks)),
      nodes: document.getElementsByTagName("*").length,
      wide: Math.max(...[document.documentElement, document.querySelector("main")].map((el) => (el ? el.scrollWidth - el.clientWidth : 0))),
      // Text that runs out of its own box (an amount over the edge of its tile, a cut button).
      spills: [...document.querySelectorAll("main :is(dd, dt, h1, h2, p, button, a, label)")]
        .filter((el) => el.clientWidth > 0 && el.scrollWidth > el.clientWidth + 1 && getComputedStyle(el).overflowX === "visible")
        .map((el) => el.textContent.trim().slice(0, 40))
        .slice(0, 3),
      // The heading's column must keep most of a phone screen (a side panel once took it).
      column: (() => {
        const box = document.querySelector("main h1")?.closest("main > * > *, main > *")?.getBoundingClientRect();
        return box ? box.width / document.querySelector("main").clientWidth : 1;
      })(),
      // Tables stack below md: none may need scrolling sideways on a phone.
      tables: [...document.querySelectorAll("main table")]
        .filter((el) => el.parentElement.scrollWidth > el.parentElement.clientWidth + 1)
        .map((el) => el.getAttribute("aria-label") ?? el.querySelector("th")?.textContent),
      alert: document.querySelector('main [role="alert"]')?.textContent?.slice(0, 80),
    }));
    await cdp.send("Emulation.setCPUThrottlingRate", { rate: 1 });
    const notes = [...new Set(errors), ...(await faults(page))];
    await cdp.send("Emulation.setCPUThrottlingRate", { rate: slow });
    if (facts.alert) notes.push(`alert: ${facts.alert}`);
    if (facts.wide > 1) notes.push(`page wider than the screen by ${facts.wide}px`);
    if (facts.spills.length) notes.push(`text over its edge: ${facts.spills.join(" | ")}`);
    if (device.isMobile && facts.tables.length) notes.push(`table wider than the screen: ${facts.tables.join(" | ")}`);
    if (device.isMobile && facts.column < 0.8) notes.push(`content gets ${Math.round(facts.column * 100)}% of the screen`);
    if (maxFreeze && facts.freeze > maxFreeze) notes.push(`freeze over ${maxFreeze} ms`);
    if (maxNodes && facts.nodes > maxNodes) notes.push(`more than ${maxNodes} elements`);
    if (notes.length) problems.push(`${name} ${label}: ${notes.join("; ")}`);
    rows.push({ label, ms, ...facts });
  };
  for (const path of screens(ids)) if (!only || path.includes(only)) await measure(path, () => page.goto(base + path));
  for (const [label, [path, act]] of Object.entries(actions)) {
    if (only && !label.includes(only)) continue;
    await page.goto(base + path);
    await settle(page);
    await page.evaluate(() => void (window.__tasks.length = 0));
    await measure(label, () => act(page));
  }
  console.log(`# ${name}${slow > 1 ? ` (processor ${slow}x slower)` : ""}\n     ms  freeze  elements  screen`);
  for (const r of rows.sort((a, b) => b.freeze - a.freeze).slice(0, Number(process.env.TOP ?? 14)))
    console.log(`${String(r.ms).padStart(7)} ${String(r.freeze).padStart(7)} ${String(r.nodes).padStart(9)}  ${r.label.replace(/[0-9a-f-]{36}/, ":id")}`);
  await browser.close();
}

// Two browsers at once: half the time, and one processor core each.
await Promise.all([run("desktop", { viewport: { width: 1440, height: 900 } }, 1), run("phone", { ...devices["Pixel 7"], colorScheme: "dark" }, 4)]);
for (const p of problems) console.log(`PROBLEM ${p.replace(/[0-9a-f-]{36}/g, ":id")}`);
process.exit(problems.length ? 1 : 0);
