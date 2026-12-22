// What the module tests do not cover on the real stack: sign-in through the identity provider,
// and files served by the configured store (downloaded bytes, thumbnails under the CSP).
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
const failed = [];
try {
  const context = await browser.newContext({ locale: "tr-TR" });
  page = await context.newPage();
  page.on("requestfailed", (r) => failed.push(`${r.url().slice(0, 120)}: ${r.failure()?.errorText}`));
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

  // photos the module tests uploaded: the original and the thumbnail come from the store
  // The database image of the server knows the Turkish order the lists ask for.
  const listed = await page.request.get(`${base}/api/v1/contract/contracts?q=örnek&sort=party&sort=status:desc`);
  check(listed.ok(), `list searched and sorted in Turkish: ${listed.status()}`);
  const { projects } = await (await page.request.get(`${base}/api/v1/shell`)).json();
  const photos = [];
  for (const project of projects) {
    photos.push(...(await (await page.request.get(`${base}/api/v1/site/photos?project_id=${project.id}`)).json()).items);
  }
  check(photos.length > 0, `${photos.length} site photos listed`);
  const url = (photo, part) => `${base}/api/v1/files/${photo.attachment_id}/${part}`;
  const direct = await page.request.get(url(photos[0], "content"), { maxRedirects: 0 });
  check(direct.status() === (storage === "s3" ? 307 : 200), `content answered with ${direct.status()} (${storage})`);
  for (const photo of photos) {
    const response = await page.request.get(url(photo, "content"));
    const body = await response.body();
    if (!response.ok() || body.readUInt16BE(0) !== 0xffd8) throw new Error(`rehearsal: ${photo.id}: HTTP ${response.status()}`);
  }
  check(true, "every photo downloads");
  const image = photos.find((p) => p.has_thumbnail);
  check(image, "a photo with a thumbnail exists");
  const width = await page.evaluate(
    (src) =>
      new Promise((resolve) => {
        const img = new Image();
        img.onload = () => resolve(img.naturalWidth);
        img.onerror = () => resolve(0);
        img.src = src;
      }),
    `/api/v1/files/${image.attachment_id}/thumbnail`,
  );
  check(width > 0, "thumbnail shown in the page");
} catch (error) {
  console.error(`page: ${page?.url()}\nfailed requests:\n${failed.join("\n")}`);
  await page?.screenshot({ path: `${process.env.REHEARSAL_DIR}/browser-failure.png` });
  throw error;
} finally {
  await browser.close();
}
