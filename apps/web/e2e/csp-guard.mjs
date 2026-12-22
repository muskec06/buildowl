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

chromium.launch = async (...args) => {
  const browser = await launch(...args);
  const newContext = browser.newContext.bind(browser);
  // E2E_INSECURE_TLS=1: the rehearsal server has a certificate of its own authority
  const ignoreHTTPSErrors = process.env.E2E_INSECURE_TLS === "1";
  browser.newContext = async (options = {}) => watch(await newContext({ ignoreHTTPSErrors, ...options }));
  browser.newPage = async (...options) => (await browser.newContext(...options)).newPage();
  return browser;
};

process.on("exit", () => {
  if (violations.length === 0) return;
  console.error(`e2e: blocked by the Content-Security-Policy:\n${[...new Set(violations)].join("\n")}`);
  process.exitCode = 1;
});
