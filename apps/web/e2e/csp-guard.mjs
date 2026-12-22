// Loaded before every e2e test (scripts/e2e.sh): a request, script or style the production
// Content-Security-Policy blocks fails the test, even when the page looks fine (D-143).
import { createRequire } from "node:module";

const { chromium } = createRequire(import.meta.url)("playwright");
const launch = chromium.launch.bind(chromium);
const violations = [];

function watch(context) {
  context.on("console", (message) => {
    if (message.text().includes("Content Security Policy")) violations.push(message.text());
  });
  return context;
}

// E2E_INSECURE_TLS=1: the rehearsal server has a certificate of its own authority (checked with
// curl there). The switch covers service workers, the context option covers `page.request`.
const ignoreHTTPSErrors = process.env.E2E_INSECURE_TLS === "1";

chromium.launch = async (options = {}) => {
  const args = [...(options.args ?? []), ...(ignoreHTTPSErrors ? ["--ignore-certificate-errors"] : [])];
  const browser = await launch({ ...options, args });
  const newContext = browser.newContext.bind(browser);
  browser.newContext = async (context = {}) => watch(await newContext({ ignoreHTTPSErrors, ...context }));
  browser.newPage = async (...options) => (await browser.newContext(...options)).newPage();
  return browser;
};

process.on("exit", () => {
  if (violations.length === 0) return;
  console.error(`e2e: blocked by the Content-Security-Policy:\n${[...new Set(violations)].join("\n")}`);
  process.exitCode = 1;
});
