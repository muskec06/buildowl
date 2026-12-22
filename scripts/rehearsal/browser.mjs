// What the module tests do not cover on the real stack: sign-in through the identity provider,
// and files served by the configured store (downloaded bytes, thumbnails under the CSP).
import { createHash } from "node:crypto";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const base = process.env.E2E_URL;
const storage = process.env.STORAGE;
const browser = await chromium.launch();

function check(cond, message) {
  if (!cond) throw new Error(`rehearsal: ${message}`);
  console.log(`ok - ${message}`);
}

let page;
try {
  const context = await browser.newContext({ locale: "tr-TR" });
  page = await context.newPage();
  await page.goto(`${base}/contract`);
  await page.getByRole("button", { name: "Örnek Kimlik ile giriş yap" }).click();
  await page.waitForURL(/^https:\/\/kimlik\.internal:8443\//);
  await page.locator("#username").fill("e2e");
  await page.locator("#password").fill("ornek-kimlik-parolasi");
  await page.locator("#kc-login").click();
  await page.getByRole("heading", { name: "Sözleşmeler" }).waitFor();
  check(new URL(page.url()).pathname === "/contract", "signed in through Keycloak, back on the page asked for");
  const cookies = await context.cookies(base);
  check(cookies.length > 0 && cookies.every((c) => c.secure && c.httpOnly), "session cookies are Secure and HttpOnly");

  const projects = await (await page.request.get(`${base}/api/v1/projects`)).json();
  const files = [];
  for (const project of projects.items ?? projects) {
    files.push(...(await (await page.request.get(`${base}/api/v1/files?project_id=${project.id}`)).json()));
  }
  check(files.length > 0, `${files.length} files listed`);
  const direct = await page.request.get(`${base}/api/v1/files/${files[0].id}/content`, { maxRedirects: 0 });
  check(direct.status() === (storage === "s3" ? 307 : 200), `content answered with ${direct.status()} (${storage})`);
  for (const file of files) {
    const response = await page.request.get(`${base}/api/v1/files/${file.id}/content`);
    const sha = createHash("sha256").update(await response.body()).digest("hex");
    if (sha !== file.sha256) throw new Error(`rehearsal: ${file.id} differs (HTTP ${response.status()})`);
  }
  check(true, "every file downloads with its recorded checksum");
  const image = files.find((f) => f.has_thumbnail);
  check(image, "an image with a thumbnail exists");
  const width = await page.evaluate(
    (src) =>
      new Promise((resolve) => {
        const img = new Image();
        img.onload = () => resolve(img.naturalWidth);
        img.onerror = () => resolve(0);
        img.src = src;
      }),
    `/api/v1/files/${image.id}/thumbnail`,
  );
  check(width > 0, "thumbnail shown in the page");
} catch (error) {
  await page?.screenshot({ path: `${process.env.REHEARSAL_DIR}/browser-failure.png` });
  throw error;
} finally {
  await browser.close();
}
